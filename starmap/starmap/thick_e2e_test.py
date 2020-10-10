"""Tests for full thick pipeline."""
import pathlib
import pytest

import dask
import numpy as np
import xarray as xr

from starmap import analysis
from starmap import convex_hull
from starmap import detection
from starmap import registration_lib
from starmap import segmentation_cellpose
from starmap import segmentation_dilation
from starmap import utils

TESTDATA = pathlib.Path(__file__).parent / 'testdata.big' / 'thick_e2e_test'


@pytest.mark.slow  # about 150 seconds
@pytest.mark.gpu
@pytest.mark.bigdata
def test_thick_e2e():
    dataset_stitch = xr.open_zarr(str(TESTDATA / 'input'))
    data_stitch = dataset_stitch['image']

    data_stitch = data_stitch.chunk({'y': 60, 'x': 60})

    data_base = detection.detect_volume_slice(data_stitch, round_base=0, stain_base='DAPI').squeeze()

    reg_all = []
    for rnd in range(data_stitch.shape[0]):
        data_rnd = data_stitch.sel(round=rnd)
        reg_rnd = registration_lib.register_round(data_rnd,
                                                  data_base,
                                                  stain_base='DAPI',
                                                  depth=(0, 25, 25),
                                                  smooth_factor=0,
                                                  register_interpolation_order=1)
        reg_all.append(reg_rnd)

    reg_all = zip(*reg_all)  # Change grouped-by-round to grouped-by-item
    data_reg, shift_orig, shift_smooth = [xr.concat(d, 'round') for d in reg_all]

    data_dapi = detection.detect_volume_slice(data_reg, round_base=9, stain_base='DAPI')
    data_dapi = data_dapi.squeeze(['round', 'channel'])
    data_rna = detection.detect_volume_slice(data_reg, round_base=9, stain_base='RNA')
    data_rna = data_rna.squeeze(['round', 'channel'])

    model_type = 'cyto'
    diameter = 50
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

    shift_orig, shift_smooth, df_signal, df_stats = dask.compute(shift_orig, shift_smooth, df_signal, df_stats)

    shift_orig_expected = [[[[0, 0, 0], [0, 0, 0], [0, 0, 0]], [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
                            [[0, 0, 0], [0, 0, 0], [0, 0, 0]]],
                           [[[2, 0, 5], [1, 0, 4], [3, 0, 5]], [[4, 0, 4], [4, 0, 1], [3, 0, 5]],
                            [[3, 0, 0], [3, 0, 4], [1, 0, 4]]],
                           [[[8, 0, 6], [7, 0, 6], [6, 0, 5]], [[8, 0, 4], [8, 0, 2], [8, 0, 6]],
                            [[7, 0, 0], [7, 0, 5], [6, 0, 5]]],
                           [[[3, -4, 22], [4, -1, 21], [4, -7, 22]], [[10, 0, 26], [7, -20, -15], [6, -1, 22]],
                            [[2, 0, 2], [3, -2, 9], [4, 0, 22]]],
                           [[[2, 0, 13], [2, 0, 12], [3, 1, 13]], [[7, 0, 13], [3, 0, 5], [3, 0, 13]],
                            [[2, 0, 0], [2, 0, 9], [1, 0, 11]]],
                           [[[0, 0, 14], [-1, 0, 12], [-2, 0, 13]], [[2, 0, 14], [-2, 0, 5], [-1, 0, 13]],
                            [[-1, 0, 12], [-3, 0, 8], [0, 0, 12]]],
                           [[[2, 0, 18], [3, 0, 18], [3, 0, 18]], [[9, 0, 20], [5, -10, -23], [3, 0, 18]],
                            [[3, 0, 18], [2, 0, 8], [2, 0, 17]]],
                           [[[-5, 0, 21], [-7, 0, 18], [-8, -2, 19]], [[0, 0, 21], [-6, -12, -20], [-6, 0, 19]],
                            [[-7, 0, 19], [-9, 0, 6], [-3, 0, 18]]],
                           [[[0, 0, 16], [-1, 0, 15], [-1, 1, 16]], [[4, 0, 17], [-1, 0, 13], [-1, 0, 15]],
                            [[-1, 0, 0], [-3, 0, 7], [0, 0, 15]]],
                           [[[-1, 3, 11], [-2, 2, 10], [-3, 4, 11]], [[0, 1, 9], [-2, 2, 4], [-3, 0, 10]],
                            [[-2, 0, 0], [-4, 0, 5], [0, 0, 10]]]]

    shift_smooth_expected = [[[[0., 0., 0.], [0., 0., 0.], [0., 0., 0.]], [[0., 0., 0.], [0., 0., 0.], [0., 0., 0.]],
                              [[0., 0., 0.], [0., 0., 0.], [0., 0., 0.]]],
                             [[[2.1, 0., 4.7], [2.5, 0., 4.6], [2.9, 0., 4.4]],
                              [[3., 0., 2.7], [2.7, 0., 3.6], [2.3, 0., 4.4]],
                              [[3.9, 0., 0.7], [2.8, 0., 2.6], [1.8, 0., 4.4]]],
                             [[[8.1, 0., 6.], [7.4, 0., 5.5], [6.6, 0., 5.]],
                              [[7.7, 0., 3.3], [7.2, 0., 4.3], [6.7, 0., 5.3]],
                              [[7.3, 0., 0.7], [7.1, 0., 3.2], [6.8, 0., 5.7]]],
                             [[[5.5, -4.1, 22.2], [5.1, -5.6, 19.9], [4.7, -7., 17.6]],
                              [[4.9, -3.2, 11.9], [4.8, -3.9, 14.6], [4.6, -4.6, 17.2]],
                              [[4.4, -2.3, 1.6], [4.4, -2.2, 9.2], [4.5, -2.1, 16.9]]],
                             [[[3.3, -0.1, 13.8], [3.1, 0.3, 12.9], [2.9, 0.7, 12.]],
                              [[3.4, -0.1, 8.1], [2.8, 0.1, 9.9], [2.1, 0.3, 11.7]],
                              [[3.6, 0., 2.3], [2.4, -0.1, 6.9], [1.3, -0.1, 11.5]]],
                             [[[0.7, 0., 13.2], [-0.7, 0., 12.6], [-2.1, 0., 12.]],
                              [[-0.2, 0., 11.8], [-0.9, 0., 11.4], [-1.6, 0., 11.1]],
                              [[-1.1, 0., 10.4], [-1.1, 0., 10.3], [-1., 0., 10.2]]],
                             [[[4.2, -1.1, 14.5], [3.7, -1.1, 14.3], [3.2, -1.1, 14.]],
                              [[4.6, -1.1, 12.9], [3.6, -1.1, 12.4], [2.6, -1.1, 11.9]],
                              [[4.9, -1.1, 11.4], [3.4, -1.1, 10.6], [1.9, -1.1, 9.9]]],
                             [[[-3.2, -1.1, 17.], [-5.8, -1.9, 15.9], [-8.4, -2.7, 14.9]],
                              [[-4.8, -1.2, 14.3], [-5.7, -1.6, 13.4], [-6.5, -1.9, 12.6]],
                              [[-6.4, -1.4, 11.5], [-5.5, -1.2, 10.9], [-4.6, -1.1, 10.4]]],
                             [[[1.2, -0.1, 18.4], [-0.1, 0.3, 16.8], [-1.4, 0.7, 15.2]],
                              [[0.4, -0.1, 10.5], [-0.4, 0.1, 12.7], [-1.3, 0.3, 14.8]],
                              [[-0.4, 0., 2.6], [-0.8, -0.1, 8.5], [-1.1, -0.1, 14.4]]],
                             [[[-0.4, 2.6, 11.3], [-1.9, 2.8, 10.6], [-3.4, 3.1, 9.9]],
                              [[-1.4, 1.3, 5.9], [-1.9, 1.3, 7.8], [-2.4, 1.3, 9.6]],
                              [[-2.4, 0.1, 0.6], [-1.9, -0.2, 4.9], [-1.4, -0.4, 9.3]]]]

    # The first three coordinates are the shift amounts.  There are no z_chunks.
    shift_orig = shift_orig.sel(shift=[0, 1, 2], z_chunk=0)
    shift_smooth = shift_smooth.sel(shift=[0, 1, 2], z_chunk=0)

    np.testing.assert_array_equal(shift_orig, shift_orig_expected)
    np.testing.assert_array_almost_equal(shift_smooth, shift_smooth_expected, decimal=1)

    df_hulls, df_signal, df_stats = dask.compute(df_hulls, df_signal, df_stats)

    assert df_hulls.shape == (14, 1)
    assert df_signal.shape == (2500, 4)
    assert df_stats.shape == (50, 5)
