"""Tests for cell_body_segmentation.py module."""
import numpy as np
from scipy import ndimage

from . import cell_body_segmentation


def test_constant_dilation_no_dilation():
    """Verify dilation works does nothing in 1-pixel dilation."""
    data = np.zeros((4, 4, 4), dtype=np.int)
    data[1:2, 1:2, 1:2] = 1
    footprint = np.array([[[1]]])
    actual = cell_body_segmentation.constant_dilation(data, footprint)
    expected = np.zeros_like(data)
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_no_overlap():
    """Verify dilation works with labels which *do not* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[1, 1] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_body_segmentation.constant_dilation(data, footprint)
    expected = np.array([[0, 1, 0, 0, 0], [1, 0, 1, 0, 0], [0, 1, 0, 2, 0], [0, 0, 2, 0, 2], [0, 0, 0, 2, 0]])
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_overlap():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_body_segmentation.constant_dilation(data, footprint)
    expected = np.array([
        [0, 0, 0, 0, 0],
        [0, 0, 1, 0, 0],
        [0, 1, 0, 2, 0],
        [0, 0, 2, 0, 2],
        [0, 0, 0, 2, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_overlap_neighbors():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[2, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_body_segmentation.constant_dilation(data, footprint)
    expected = np.array([
        [0, 0, 0, 0, 0],
        [0, 0, 1, 2, 0],
        [0, 1, 0, 0, 2],
        [0, 0, 1, 2, 0],
        [0, 0, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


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
    actual = cell_body_segmentation.constant_dilation(data, footprint, num_iterations=2)
    expected = np.array([
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 1, 1, 0, 1, 2, 0, 2, 2, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_overlap_iterations_2_asym():
    """Verify multi-iteration overlapping dilation with asymmetric footprint."""
    data = np.array([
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
    actual = cell_body_segmentation.constant_dilation(data, footprint, num_iterations=2)
    expected = np.array([
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 1, 1, 0, 1, 2, 0, 2, 2, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)
