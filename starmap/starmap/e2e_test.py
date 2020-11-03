"""Tests for running all pipeline stages outside of pipeline framework."""
import pathlib
import pytest

import dask
import numpy as np
import xarray as xr

from starmap import analysis
from starmap import convex_hull
from starmap import featurization
from starmap import registration_lib
from starmap import registration_dots
from starmap import registration_utils
from starmap import selection
from starmap import segmentation_cellpose
from starmap import segmentation_dilation
from starmap import storage
from starmap import utils

TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big'


@pytest.mark.slow  # about 150 seconds
@pytest.mark.gpu
@pytest.mark.bigdata
def test_e2e():
    data_stitch = storage.read_array(str(TESTDATA_BIG / '20201028ofc200retro4v2.stamp'))

    data_base = data_stitch.sel(round=0)
    data_base = selection.sel_coord(data_base, 'encoding', 'DAPI').squeeze('channel')

    comb_channels = [0, 1, 2, 4]
    data_comb = data_stitch.sel(round=range(6), channel=comb_channels)
    shifts_comb = registration_dots.calculate_shifts(data_comb, chn_base=1)
    shifts_comb = shifts_comb[..., 2, :3]

    data_reg = []

    shifts_comb_base = None
    for rnd in range(data_stitch.shape[0]):
        data_stitch_rnd = data_stitch.sel(round=rnd)
        data_rnd_base = selection.sel_coord(data_stitch_rnd, 'encoding', 'DAPI').squeeze('channel')
        shifts_rnd = registration_lib.calculate_shifts(data_base, data_rnd_base)
        shifts_rnd = shifts_rnd[..., :3]

        num_channels = len(data_stitch['channel'])
        shifts_rnd = xr.concat([shifts_rnd for _ in range(num_channels)], dim='channel')
        shifts_rnd['channel'] = range(num_channels)
        if rnd == 0:
            shifts_comb_base = shifts_rnd

        if rnd < 6:
            shifts = registration_utils.combine_shifts(shifts_rnd, shifts_comb.sel(round=rnd), shifts_comb_base)
        else:
            shifts = shifts_rnd

        smoothing_chunks = {'z_chunk': 1, 'y_chunk': -1, 'x_chunk': -1, 'shift': -1}
        smoothing_factor = 0.2
        shifts_smoothed = registration_utils.smooth_shifts(shifts, smoothing_chunks, smoothing_factor)

        depth = (0, 5, 5)
        order = 3
        data_reg_rnd = registration_lib.apply_shifts(data_stitch_rnd, shifts_smoothed, depth, order)

        data_reg.append(data_reg_rnd)
    data_reg = xr.concat(data_reg, 'round')

    data_dapi = data_reg.sel(round=7)
    data_dapi = selection.sel_coord(data_dapi, 'encoding', 'DAPI').squeeze('channel')

    data_rna = data_reg.sel(round=7)
    data_rna = selection.sel_coord(data_rna, 'encoding', 'RNA').squeeze('channel')

    model_type = 'cyto'
    diameter = 100
    gpu = True
    net_avg = False  # Testing only: less accurate, but faster.
    tile = False  # Testing only: less accurate, but faster.
    augment = False  # Default (less accurage, but faster)
    cellprob_threshold = 0
    depth_seg = (0, 50, 50)

    data_nuc_seg = segmentation_cellpose.segment_cellpose(data_dapi, model_type, diameter, gpu, net_avg, tile,
                                                          cellprob_threshold, augment, depth_seg)
    data_cell_seg = segmentation_cellpose.segment_cellpose(data_rna, model_type, diameter, gpu, net_avg, tile,
                                                           cellprob_threshold, augment, depth_seg)

    expand_fp = utils.ellipsoid(3, 1, 1)
    expand_iters = 3
    data_cell_expand_seg = segmentation_dilation.segment_dilation(data_cell_seg, expand_fp, expand_iters)

    depth_hulls = np.array(depth_seg) + expand_iters * (np.asarray((3, 1, 1)) // 2)
    df_hulls = convex_hull.find_hulls(data_cell_expand_seg, tuple(depth_hulls))

    df_signal, df_stats = analysis.analyze(data_reg, data_nuc_seg, data_cell_expand_seg)

    assert df_signal.shape[1] == 4
    assert df_stats.shape[1] == 5

    featurize_round_base = 0
    featurize_depth = (0, 10, 10)
    featurize_minmass = 100
    featurize_diameter = (3, 5, 5)
    featurize_separation = (3, 5, 5)
    featurize_crop = (3, 5, 5)
    df_coords, df_signal = featurization.extract_features(data_reg, featurize_round_base, featurize_depth,
                                                          featurize_minmass, featurize_diameter, featurize_separation,
                                                          featurize_crop)

    assert df_coords.shape[1] == 5
    assert df_signal.shape[1] == 3
