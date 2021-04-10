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
from starmap import utils

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')

# @pytest.fixture(autouse=True)
# def mxnet_autotune_off(monkeypatch):
#     # Turn off auto-tune to remove extra randomness.
#     monkeypatch.setenv('MXNET_CUDNN_AUTOTUNE_DEFAULT', '0')


def read(fname):
    data = tifffile.imread(os.path.join(TESTDATA, fname))
    return da.from_array(data.squeeze())


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_nucleus():
    """Tests segmentation on dask array."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected.tiff')

    actual = segmentation_cellpose.segment(image, [0, 0],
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
def test_segment_nucleus_arr():
    """Tests segmentation on xarray DataArray, using the same underlying parameters as previous test."""
    image = read('segment_80x224x224_input.tiff')
    image_arr = utils.wrap_xr(image, [2], resolution=[300, 100, 100])

    expected = read('segment_80x224x224_expected.tiff')
    expected_arr = utils.wrap_xr(expected, [2], resolution=[300, 100, 100])

    actual_arr = segmentation_cellpose.segment_nucleus_arr(image_arr,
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
@pytest.mark.slow(reason='35 seconds')
def test_segment_cell():
    """Tests cell segmentation on dask array."""
    image_nucleus = read('segment_cell_80x224x224_input_dapi.tiff')
    image_cell = read('segment_cell_80x224x224_input_rna.tiff')
    image = da.stack([image_cell, image_nucleus], axis=-1)

    expected = read('segment_cell_80x224x224_expected.tiff')

    actual = segmentation_cellpose.segment(image, [1, 2],
                                           'cyto',
                                           diameter=30,
                                           gpu=True,
                                           net_avg=False,
                                           augment=False,
                                           tile=False,
                                           cellprob_threshold=0,
                                           depth=(10, 30, 30))
    actual = actual.compute()
    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_cell_80x224x224_expected.tiff'), actual, compress=9)
    assert_eq(actual, expected)


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cell_filter():
    """Tests cell segmentation on dask array."""
    image_nucleus = read('segment_cell_80x224x224_input_dapi.tiff')
    image_cell = read('segment_cell_80x224x224_input_rna.tiff')
    image = da.stack([image_cell, image_nucleus], axis=-1)

    expected = read('segment_cell_80x224x224_filter_expected.tiff')

    actual = segmentation_cellpose.segment(image, [1, 2],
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
    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_cell_80x224x224_filter_expected.tiff'), actual, compress=9)
    assert_eq(actual, expected)


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cell_arr():
    """Tests cell segmentation on xarray DataArray, using the same underlying parameters as previous test."""
    image_nucleus = read('segment_cell_80x224x224_input_dapi.tiff')
    image_nucleus_arr = utils.wrap_xr(image_nucleus, [2], resolution=[300, 100, 100])

    image_cell = read('segment_cell_80x224x224_input_rna.tiff')
    image_cell_arr = utils.wrap_xr(image_cell, [2], resolution=[300, 100, 100])

    expected = read('segment_cell_80x224x224_expected.tiff')
    expected_arr = utils.wrap_xr(expected, [2], resolution=[300, 100, 100])

    actual_arr = segmentation_cellpose.segment_cell_arr(image_cell_arr,
                                                        image_nucleus_arr,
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
def test_segment_smooth():
    """Tests smoothing prior to segmentation."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected_smooth.tiff')

    actual = segmentation_cellpose.segment(image, [0, 0],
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
def test_segment_nucleus_arr_smooth():
    """Tests smoothing prior to segmentation with xarray input, using the same underlying parameters as previous test."""
    image = read('segment_80x224x224_input.tiff')
    image_arr = utils.wrap_xr(image, [2], resolution=[300, 100, 100])

    expected = read('segment_80x224x224_expected_smooth.tiff')
    expected_arr = utils.wrap_xr(expected, [2], resolution=[300, 100, 100])

    actual_arr = segmentation_cellpose.segment_nucleus_arr(image_arr,
                                                           'cyto',
                                                           diameter_um=3,
                                                           gpu=True,
                                                           net_avg=False,
                                                           augment=False,
                                                           tile=False,
                                                           cellprob_threshold=0,
                                                           filter_sigma_nm=300)
    xr.testing.assert_identical(actual_arr, expected_arr)


@pytest.mark.gpu
@pytest.mark.slow(reason='180 seconds')
def test_segment_cellpose_2blocks():
    """Tests multiple chunks."""
    image = read('segment_80x224x448_input.tiff')
    expected = read('segment_80x224x448_expected.tiff')

    image = image.rechunk({2: 224})

    actual = segmentation_cellpose.segment(image, [0, 0],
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
