"""Tests for segmentation.py module."""
import os

import dask.array as da
import numpy as np
import pytest
import xarray as xr
from scipy import ndimage

from starmap import segmentation_dilation, utils

TESTDATA = os.path.join(os.path.dirname(__file__), "testdata")


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_no_dilation():
    """Verify dilation works does nothing in 1-pixel dilation."""
    data = np.zeros((4, 4, 4), dtype=np.int64)
    data[1:2, 1:2, 1:2] = 1
    footprint = np.array([[[1]]])
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = data
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_no_overlap():
    """Verify dilation works with labels which *do not* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int64)
    data[1, 1] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array(
        [
            [0, 1, 0, 0, 0],
            [1, 1, 1, 0, 0],
            [0, 1, 0, 2, 0],
            [0, 0, 2, 2, 2],
            [0, 0, 0, 2, 0],
        ]
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_overlap():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int64)
    data[2, 2] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array(
        [
            [0, 0, 0, 0, 0],
            [0, 0, 1, 0, 0],
            [0, 1, 1, 2, 0],
            [0, 0, 2, 2, 2],
            [0, 0, 0, 2, 0],
        ]
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_overlap_neighbors():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int64)
    data[2, 2] = 1
    data[2, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array(
        [
            [0, 0, 0, 0, 0],
            [0, 0, 1, 2, 0],
            [0, 1, 1, 2, 2],
            [0, 0, 1, 2, 0],
            [0, 0, 0, 0, 0],
        ]
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_overlap_iterations_2():
    """Verify overlapping dilation works with multiple iterations."""
    data = np.array(
        [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
    )

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint, iterations=2)
    expected = np.array(
        [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 1, 1, 1, 1, 2, 2, 2, 2, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_overlap_iterations_2_asym_chunked():
    """Verify multi-iteration overlapping dilation with asymmetric footprint."""
    data = np.array(
        [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
    )

    footprint = np.array(
        [
            [0, 0, 1, 0, 0],
            [0, 0, 1, 0, 0],
            [0, 1, 1, 1, 0],
            [0, 0, 1, 0, 0],
            [0, 0, 1, 0, 0],
        ]
    )

    data = da.from_array(data, chunks=(4, 5))

    actual = segmentation_dilation.segment_dilation(
        data, footprint, iterations=2
    ).compute()
    expected = np.array(
        [
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 1, 1, 1, 1, 2, 2, 2, 2, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
            [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        ]
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_constant_dilation_arr():
    """Verify dilation works with xarray."""
    data = np.zeros((7, 11, 11), dtype=np.int64)
    data[3, 5, 5] = 1
    data_arr = utils.wrap_xr(data, [0], resolution=[200, 100, 100])

    actual_arr = segmentation_dilation.segment_dilation_arr(
        data_arr, footprint_nm=200, iterations=2
    )
    expected_arr = utils.wrap_xr(arr_testdata(), [0], resolution=[200, 100, 100])

    xr.testing.assert_identical(actual_arr, expected_arr)


def arr_testdata():
    return np.array(
        [
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0],
                [0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0],
                [0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0],
                [0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0],
                [0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
            [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            ],
        ]
    )
