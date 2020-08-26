"""Tests for full thick pipeline."""

import pathlib

import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr

from starmap import analysis
from starmap import detection
from starmap import registration_lib
from starmap import segmentation_cellpose
from starmap import segmentation_dilation

TESTDATA = pathlib.Path(__file__).parent / 'testdata'


def test_thick_e2e():
    data_stitch = []
    for rnd in range(6):
        encoding = ['DAPI'] + [f'r{rnd}c{chn}' for chn in range(1, 4)]
        data_rnd = da.zeros((1, 4, 64, 128, 128), chunks=(1, 1, 64, 64, 64))
        coords = {'round': [rnd], 'encoding': ('channel', encoding)}
        data_rnd = xr.DataArray(data_rnd, dims=['round', 'channel', 'z', 'y', 'x'], coords=coords)
        data_rnd = data_rnd.stack(volume=('round', 'channel')).transpose('volume', ...)
        data_stitch.append(data_rnd)
    data_stitch = xr.concat(data_stitch, dim='volume')

    round_base = 0
    stain_base = 'DAPI'
    depth = (0, 10, 10)
    data_reg, shift_orig, shift_smooth = registration_lib.register(data_stitch, round_base, stain_base, depth)
    assert data_reg.shape == (24, 64, 128, 128)
    assert data_reg.dtype == np.float
    assert shift_orig.shape == (6, 1, 2, 2, 5)
    assert shift_smooth.shape == (6, 1, 2, 2, 5)

    round_base = 0
    stain_base = 'DAPI'
    data_detect_slice = detection.detect_volume_slice(data_reg, round_base, stain_base)
    assert data_detect_slice.shape == (64, 128, 128)
    assert data_detect_slice.dtype == np.float

    clip_sigma = (3, 3)
    hysteresis_sigma = (1, 4)
    depth = (0, 10, 10)
    data_detect = detection.detect(data_detect_slice, clip_sigma, hysteresis_sigma, depth)
    assert data_detect.shape == (64, 128, 128)
    assert data_detect.dtype == np.bool

    model_type = 'cyto'
    gpu = True
    net_avg = True
    tile = True
    cellprob_threshold = 0
    depth = 10
    data_nuc_seg = segmentation_cellpose.segment_cellpose(data_detect, model_type, gpu, net_avg, tile,
                                                          cellprob_threshold, depth)
    assert data_nuc_seg.shape == (64, 128, 128)
    assert data_nuc_seg.dtype == np.int64

    footprint = ndimage.generate_binary_structure(3, 1)
    iterations = 2
    data_cb_seg = segmentation_dilation.segment_dilation(data_nuc_seg, footprint, iterations)
    assert data_cb_seg.shape == (64, 128, 128)
    assert data_cb_seg.dtype == np.int64

    df_nuc, df_cb, df_nuc_loc, df_cb_loc = analysis.analyze(data_reg, data_nuc_seg, data_cb_seg)
    assert df_nuc.shape[1] == 3
    assert df_cb.shape[1] == 3
    assert df_nuc_loc.shape[1] == 5
    assert df_cb_loc.shape[1] == 1
