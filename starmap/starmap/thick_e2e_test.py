"""Tests for full thick pipeline."""
import pathlib
import pytest

import dask
import numpy as np
from scipy import ndimage
import xarray as xr

from starmap import analysis
from starmap import detection
from starmap import registration_lib
from starmap import segmentation_cellpose
from starmap import segmentation_dilation

TESTDATA = pathlib.Path(__file__).parent / 'testdata.big' / 'thick_e2e_test'


@pytest.mark.slow
@pytest.mark.gpu
@pytest.mark.bigdata
def test_thick_e2e():
    dataset_stitch = xr.open_zarr(str(TESTDATA / 'input'))
    data_stitch = dataset_stitch['thick_e2e_test']

    # TODO: Add chunking once a dataset without warping is available.

    data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch,
                                                                   round_base=0,
                                                                   stain_base='DAPI',
                                                                   depth=(0, 25, 25))

    data_dapi = detection.detect_volume_slice(data_reg, round_base=9, stain_base='DAPI')
    data_rna = detection.detect_volume_slice(data_reg, round_base=9, stain_base='RNA')

    model_type = 'cyto'
    diameter = 50
    gpu = True
    net_avg = True
    tile = True
    cellprob_threshold = 0
    depth_seg = (0, 100, 100)

    data_nuc_seg = segmentation_cellpose.segment_cellpose(data_dapi, model_type, diameter, gpu, net_avg, tile,
                                                          cellprob_threshold, depth_seg)
    data_cb_seg = segmentation_cellpose.segment_cellpose(data_rna, model_type, diameter, gpu, net_avg, tile,
                                                         cellprob_threshold, depth_seg)

    df_nuc, df_cb, df_nuc_loc, df_cb_loc = analysis.analyze(data_reg, data_nuc_seg, data_cb_seg)
    shift_orig, df_nuc, df_cb, df_nuc_loc, df_cb_loc = dask.compute(shift_orig, df_nuc, df_cb, df_nuc_loc, df_cb_loc)

    shift0_expected = [
        [0, 0, 0],
        [0, -7, -6],
        [0, -2, -3],
        [0, -3, 0],
        [0, 1, -4],
        [0, 10, 0],
        [-2, 1, 2],
        [-2, 11, -2],
        [-2, -6, 2],
        [0, 5, 9],
    ]

    shift1_expected = [
        [[[0, 0, 0], [0, 0, 0]], [[0, 0, 0], [0, 0, 0]]],
        [[[1, 1, 0], [0, 0, -14]], [[0, 1, 4], [3, 0, -60]]],
        [[[3, 2, -6], [3, 3, -10]], [[3, 0, -5], [5, 2, -67]]],
        [[[2, 1, -6], [2, 2, -10]], [[2, 0, -4], [4, 2, -66]]],
        [[[2, 3, -6], [2, 4, -10]], [[2, 1, -5], [4, 3, -67]]],
        [[[0, 4, -8], [-1, 6, -10]], [[-1, 2, -11], [1, 5, -72]]],
        [[[-2, 4, 0], [-2, 6, -15]], [[-1, 2, -16], [2, 5, -77]]],
        [[[-2, 3, 0], [-2, 6, -17]], [[2, 2, -24], [2, 4, -79]]],
        [[[-3, 4, 0], [-2, 4, -17]], [[-1, 3, -17], [2, 3, -76]]],
        [[[0, 7, -9], [2, 3, -15]], [[0, 2, -6], [2, 1, -67]]],
    ]
    np.testing.assert_array_equal(shift_orig[0][:, 0, 0, 0, :3], shift0_expected)
    np.testing.assert_array_equal(shift_orig[1][:, 0, :, :, :3], shift1_expected)

    assert df_nuc.shape == (11800, 4)
    assert df_cb.shape == (11200, 4)
    assert df_nuc_loc.shape == (236, 5)
    assert df_cb_loc.shape == (224, 1)
