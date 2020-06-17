"""Tests for segmentation.py module."""
import os
from pathlib import Path

import dask.array as da
import numpy as np
import pytest
from scipy import ndimage
import tifffile

from . import segmentation

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.gpu
@pytest.mark.slow
def test_segment(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = tifffile.imread(os.path.join(TESTDATA, 'segment_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, 'segment_expected.tiff'))
    model_dir = os.path.join(TESTDATA, 'cellpose_models')

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation.segment(image, 'cyto', 0, gpu=True, net_avg=False, tile=False, model_dir=Path(model_dir))

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert actual.max() == expected.max()  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001


@pytest.mark.gpu
@pytest.mark.slow
def test_segment_chunked(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = tifffile.imread(os.path.join(TESTDATA, 'segment_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, 'segment_expected_chunk.tiff'))
    model_dir = os.path.join(TESTDATA, 'cellpose_models')

    image = da.from_array(image, chunks=(80, 128, 128))
    depth = (0, 96, 96)

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation.segment(image, 'cyto', depth, gpu=True, net_avg=False, tile=False, model_dir=Path(model_dir))
    actual = actual.compute(scheduler='processes')

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert len(np.unique(actual)) == len(np.unique(expected))  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001


def test_constant_dilation_no_dilation():
    """Verify dilation works does nothing in 1-pixel dilation."""
    data = np.zeros((4, 4, 4), dtype=np.int)
    data[1:2, 1:2, 1:2] = 1
    footprint = np.array([[[1]]])
    actual = segmentation.constant_dilation(data, footprint)
    expected = np.zeros_like(data)
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_no_overlap():
    """Verify dilation works with labels which *do not* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[1, 1] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation.constant_dilation(data, footprint)
    expected = np.array([
        [0, 1, 0, 0, 0],
        [1, 0, 1, 0, 0],
        [0, 1, 0, 2, 0],
        [0, 0, 2, 0, 2],
        [0, 0, 0, 2, 0],
    ])
    np.testing.assert_array_equal(actual, expected)


def test_constant_dilation_overlap():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = segmentation.constant_dilation(data, footprint)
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
    actual = segmentation.constant_dilation(data, footprint)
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
    actual = segmentation.constant_dilation(data, footprint, iterations=2)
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

    actual = segmentation.constant_dilation(data, footprint, iterations=2).compute()
    expected = np.array([
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 1, 1, 0, 1, 2, 0, 2, 2, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 1, 1, 1, 2, 2, 2, 0, 0],
        [0, 0, 0, 1, 0, 0, 2, 0, 0, 0],
    ])
    np.testing.assert_array_equal(actual, expected)
