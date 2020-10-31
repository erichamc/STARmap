"""Tests for pipeline_thin.py"""
import pathlib

import xarray as xr
import pytest

from starmap import featurization
from starmap import normalization as normalization_lib
from starmap import preprocess as preprocess_lib
from starmap import registration_dots

TESTDATA = pathlib.Path(__file__).parent / 'testdata'


@pytest.mark.smoke
def test_thin_e2e():
    data_stitch = xr.open_zarr(str(TESTDATA / 'thin_chunk'))['image']
    data_stitch = data_stitch.chunk({'z': -1, 'y': -1, 'x': -1})

    psf = xr.open_zarr(str(TESTDATA / 'thin_psf'))['psf']
    psf = psf.sel(channel=range(4))

    deconv_depth_psf_multiplier = 0
    deconv_iters = 2
    tophat_selem = None  #utils.ellipsoid(3, 9, 9)
    filter_sigma = None  #(1, 3, 3)
    bg_subtract = None
    data_preprocess = preprocess_lib.preprocess(data_stitch, psf, deconv_depth_psf_multiplier, deconv_iters,
                                                tophat_selem, filter_sigma, bg_subtract)

    normalize_channel_base = 1
    data_normalize = xr.concat(
        [normalization_lib.normalize(data_preprocess.sel(round=[rnd]), normalize_channel_base) for rnd in range(6)],
        dim='round')

    register_channel_base = 0
    register_depth = (0, 10, 10)
    register_smooth_factor = None
    register_upsample_factor = 1
    data_register, shifts_orig, shifts_smooth = registration_dots.register(data_normalize, register_channel_base,
                                                                           register_depth, register_smooth_factor,
                                                                           register_upsample_factor)

    featurize_round_base = 0
    featurize_depth = (0, 10, 10)
    featurize_minmass = 100
    featurize_diameter = (3, 5, 5)
    featurize_separation = (3, 5, 5)
    featurize_crop = (1, 3, 3)
    df_coords, df_signal = featurization.extract_features(data_register, featurize_round_base, featurize_depth,
                                                          featurize_minmass, featurize_diameter, featurize_separation,
                                                          featurize_crop)

    assert data_register.shape == (6, 4, 20, 160, 160)
    assert shifts_orig.shape == (6, 4, 1, 1, 1, 3, 5)
    assert shifts_smooth.shape == (6, 4, 1, 1, 1, 3, 5)

    assert df_coords.shape[1] == 5
    assert df_signal.shape[1] == 3
