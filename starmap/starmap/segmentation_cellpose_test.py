"""Tests for segmentation.py module."""
# pylint: disable=unused-argument
import os

import dask
import dask.array as da
from dask.array.utils import assert_eq
import numpy as np
import pytest
import tifffile
import xarray as xr

from starmap import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture
def mxnet_autotune_off(monkeypatch, autouse=True):
    monkeypatch.setenv('MXNET_CUDNN_AUTOTUNE_DEFAULT', '0')


def read(fname):
    data = tifffile.imread(os.path.join(TESTDATA, fname))
    return da.from_array(data.squeeze())


def wrap_xr(data, channels):

    data = da.stack([data for _ in range(len(channels))])
    data = data[None]

    coords = {
        'round': [0],
        'channel': channels,
        'z': range(data.shape[2]),
        'y': range(data.shape[3]),
        'x': range(data.shape[4]),
    }
    for coord in ['encoding', 'display', 'fluorophore', 'kind']:
        coords[coord] = ('channel', [f'{coord}_{chn}' for chn in channels])

    arr = xr.DataArray(data,
                       dims=['round', 'channel', 'z', 'y', 'x'],
                       coords=coords,
                       attrs={'resolution': [300, 100, 100]},
                       name='image')

    return arr


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose():
    """Tests segmentation on dask array."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected.tiff')

    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(10, 30, 30))
    actual = actual.compute()
    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x224_expected.tiff'), actual, compress=9)
    assert_eq(actual, expected)


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose_arr():
    """Tests segmentation on xarray DataArray, using the same underlying parameters as previous test."""
    image = read('segment_80x224x224_input.tiff')
    image_arr = wrap_xr(image, [0, 1, 2, 3])

    expected = read('segment_80x224x224_expected.tiff')
    expected_arr = wrap_xr(expected, [2])

    actual_arr = segmentation_cellpose.segment_cellpose_arr(image_arr,
                                                            'encoding_2',
                                                            'cyto',
                                                            diameter_um=3,
                                                            gpu=True,
                                                            net_avg=False,
                                                            augment=False,
                                                            tile=False,
                                                            cellprob_threshold=0)
    actual_arr = actual_arr.compute()
    xr.testing.assert_identical(actual_arr, expected_arr)


@pytest.mark.gpu
@pytest.mark.slow(reason='30 seconds')
def test_segment_cellpose_smooth():
    """Tests smoothing prior to segmentation."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected_smooth.tiff')

    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(10, 30, 30),
                                                    filter_sigma=(1, 3, 3))
    actual = actual.compute()
    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x224_expected_smooth.tiff'), actual, compress=9)
    assert_eq(actual, expected)


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose_smooth_arr():
    """Tests smoothing prior to segmentation with xarray input, using the same underlying parameters as previous test."""
    image = read('segment_80x224x224_input.tiff')
    image_arr = wrap_xr(image, [0, 1, 2, 3])

    expected = read('segment_80x224x224_expected_smooth.tiff')
    expected_arr = wrap_xr(expected, [2])

    actual_arr = segmentation_cellpose.segment_cellpose_arr(image_arr,
                                                            'encoding_2',
                                                            'cyto',
                                                            diameter_um=3,
                                                            gpu=True,
                                                            net_avg=False,
                                                            augment=False,
                                                            tile=False,
                                                            cellprob_threshold=0,
                                                            filter_sigma_nm=300)
    actual_arr = actual_arr.compute()
    xr.testing.assert_identical(actual_arr, expected_arr)


@pytest.mark.gpu
@pytest.mark.slow(reason='180 seconds')
def test_segment_cellpose_2blocks():
    """Tests multiple chunks."""
    image = read('segment_80x224x448_input.tiff')
    expected = read('segment_80x224x448_expected.tiff')

    image = image.rechunk({2: 224})

    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(10, 30, 30))

    with dask.config.set(scheduler='synchronous'):  # Do computations in series to run on single GPU.
        actual = actual.compute()

    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x448_expected.tiff'), actual, compress=9)
    assert_eq(actual, expected)
