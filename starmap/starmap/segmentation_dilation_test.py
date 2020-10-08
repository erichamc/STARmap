"""Tests for segmentation.py module."""
import os

import dask.array as da
import numpy as np
from scipy import ndimage
import pytest

from starmap import segmentation_dilation

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.smoke
def test_constant_dilation_no_dilation():
    """Verify dilation works does nothing in 1-pixel dilation."""
    data = np.zeros((4, 4, 4), dtype=np.int)
    data[1:2, 1:2, 1:2] = 1
    footprint = np.array([[[1]]])
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = data
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
def test_constant_dilation_no_overlap():
    """Verify dilation works with labels which *do not* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[1, 1] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array([
        [0, 1, 0, 0, 0],
        [1, 1, 1, 0, 0],
        [0, 1, 0, 2, 0],
        [0, 0, 2, 2, 2],
        [0, 0, 0, 2, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
def test_constant_dilation_overlap():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array([
        [0, 0, 0, 0, 0],
        [0, 0, 1, 0, 0],
        [0, 1, 1, 2, 0],
        [0, 0, 2, 2, 2],
        [0, 0, 0, 2, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
def test_constant_dilation_overlap_neighbors():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[2, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint)
    expected = np.array([
        [0, 0, 0, 0, 0],
        [0, 0, 1, 2, 0],
        [0, 1, 1, 2, 2],
        [0, 0, 1, 2, 0],
        [0, 0, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
def test_constant_dilation_overlap_iterations_2():
    """Verify overlapping dilation works with multiple iterations."""
    data = np.array([
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    ])

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation_dilation.segment_dilation(data, footprint, iterations=2)
    expected = np.array([
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 1, 1, 1, 1, 2, 2, 2, 2, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.smoke
def test_constant_dilation_overlap_iterations_2_asym_chunked():
    """Verify multi-iteration overlapping dilation with asymmetric footprint."""
    data = np.array([
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    ])

    footprint = np.array([
        [0, 0, 1, 0, 0],
        [0, 0, 1, 0, 0],
        [0, 1, 1, 1, 0],
        [0, 0, 1, 0, 0],
        [0, 0, 1, 0, 0],
    ])

    data = da.from_array(data, chunks=(4, 5))

    actual = segmentation_dilation.segment_dilation(data, footprint, iterations=2).compute()
    expected = np.array([
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 1, 1, 1, 1, 2, 2, 2, 2, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)
