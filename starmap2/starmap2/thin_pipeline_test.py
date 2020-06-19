"""Tests for pipeline_thin.py"""
import os
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from trackpy import artificial
import xarray as xr

from starmap2 import featurization
from starmap2 import normalization as normalization_lib
from starmap2 import preprocess as preprocess_lib
from starmap2 import registration_dots
from starmap2 import storage
from starmap2 import thin_models

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = 'dev_thin_' + uuid.uuid4().hex[:16]
    schema, models = thin_models.get_schema(prefix, f'{tmp_path}/processed/', f'{tmp_path}/viz/')
    yield models
    schema.drop(force=True)


def test_register_to_analyze2():
    data_stitch = xr.open_zarr(os.path.join(TESTDATA, 'thin_chunk'))['image']

    psf = xr.open_zarr(os.path.join(TESTDATA, 'thin_psf'))['counts']
    psf = psf.sel(wavelength_nm=[405, 775, 617, 665])

    deconv_chunk_xy = len(data_stitch.coords['x'])
    deconv_depth_psf_multiplier = 0
    deconv_iters = 2
    tophat_selem = None  #utils.ellipsoid(3, 9, 9)
    filter_sigma = None  #(1, 3, 3)
    data_preprocess = preprocess_lib.preprocess(data_stitch, psf, deconv_chunk_xy, deconv_depth_psf_multiplier,
                                                deconv_iters, tophat_selem, filter_sigma)

    normalize_channel_base = 1
    data_normalize = normalization_lib.normalize(data_preprocess, normalize_channel_base)

    register_round_base = 0
    register_channel_base = 0
    register_depth_xy = 10
    register_depth_z = 0
    register_smooth_factor = None
    register_upsample_factor = 1
    data_register, shifts_orig, shifts_smooth = registration_dots.register(data_normalize, register_round_base,
                                                                           register_channel_base, register_depth_xy,
                                                                           register_depth_z, register_smooth_factor,
                                                                           register_upsample_factor)

    featurize_round_base = 0
    featurize_xy_depth = 10
    featurize_minmass = 100
    featurize_diameter = (3, 5, 5)
    featurize_separation = (3, 5, 5)
    featurize_crop = (1, 3, 3)
    df_featurize = featurization.extract_features(data_register, featurize_round_base, featurize_xy_depth,
                                                  featurize_minmass, featurize_diameter, featurize_separation,
                                                  featurize_crop)

    assert data_register.shape == (6, 4, 20, 160, 160)
    assert shifts_orig.shape == (6, 4, 1, 1, 1, 3, 5)
    assert shifts_smooth.shape == (6, 4, 1, 1, 1, 3, 5)
    assert df_featurize.shape[1] == 53


@pytest.mark.db
def test_register_to_analyze(models, tmp_path):
    acq_name = 'test_register_to_analyze'
    acq_path = f'{tmp_path}/raw/{acq_name}'
    os.makedirs(acq_path)

    prefixes = [f'{acq_path}/round_0', f'{acq_path}/round_1']
    schema = {
        'rounds': [{
            'kind': 'combinatorial',
            'channels': [{
                'encoding': 'A'
            }, {
                'encoding': 'G'
            }]
        }, {
            'kind': 'combinatorial',
            'channels': [{
                'encoding': 'A'
            }, {
                'encoding': 'G'
            }],
        }]
    }

    models.add_acquisition(acq_name, acq_path, schema)

    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent'))

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    models.Stitch.insert1(stitch)

    data_stitch = create_dataset()

    models.PreprocessParams.insert1(
        dict(deconv_psf_dirname='test_psf',
             deconv_chunk_xy=200,
             deconv_depth_psf_multiplier=2,
             deconv_iters=20,
             tophat_selem=None,
             filter_sigma=None,
             preprocess_params_name='test_psf'))
    preprocess = dict(**stitch, preprocess_params_name='test_psf')
    models.Preprocess.insert1(preprocess)

    models.NormalizeParams.insert1(dict(normalize_params_name='r0', normalize_channel_base=0))
    normalize = dict(**preprocess, normalize_params_name='r0')
    models.Normalize().insert1(normalize)

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefixes[rnd]})

        stitch_round_key = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_round_key)
        models.StitchRoundViz().make(stitch_round_key)

        stitch_round = (models.StitchRound & stitch_round_key).fetch1()
        dask.compute(storage.write_array(data_stitch[rnd], stitch_round['stitch_round_path']))

        preprocess_rnd = {**preprocess, 'preprocess_round': rnd}
        models.PreprocessRound().make(preprocess_rnd)
        models.PreprocessRoundViz().make(preprocess_rnd)

        normalize_rnd = {**normalize, 'normalize_round': rnd}
        models.NormalizeRound().make(normalize_rnd)

    models.RegisterParams.insert1(
        dict(register_params_name='r0-c0-d4',
             register_round_base=0,
             register_channel_base=0,
             register_depth_xy=200,
             register_depth_z=0,
             register_upsample_factor=1))
    register = dict(**normalize, register_params_name='r0-c0-d4')
    models.Register().make(register)
    models.RegisterViz().make(register)

    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5',
             featurize_round_base=0,
             featurize_xy_depth=10,
             featurize_minmass=100,
             featurize_diameter=(3, 5, 5),
             featurize_separation=(3, 5, 5),
             featurize_crop=[1, 3, 3]))
    featurize = dict(**register, featurize_params_name='r0-3/5/5')
    models.Featurize().make(featurize)


def create_dataset():
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)
    data01 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)

    data10 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)
    data11 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)

    def make_arr(d_list, rnd):
        data = da.from_array(np.stack(d_list))
        dims = ['channel', 'z', 'y', 'x']
        arr = xr.DataArray(data,
                           dims=dims,
                           coords={'encoding': ('channel', ['A', 'G'])},
                           name='image',
                           attrs={'resolution': [1, 1, 1]})
        arr = arr.expand_dims({'round': [rnd]})
        return arr.stack(volume=('round', 'channel')).transpose('volume', ...)

    return make_arr([data00, data01], 0), make_arr([data10, data11], 1)
