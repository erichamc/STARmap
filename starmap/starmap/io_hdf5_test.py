"""Tests for io_hdf5_test.py module."""
import pathlib

import numpy as np
import pytest

from starmap import io_hdf5

TESTDATA = pathlib.Path(__file__).parent / 'testdata'


@pytest.mark.smoke
@pytest.mark.parametrize('max_img_slice_bytes', [6e8, 1500])
def test_zoom_xy_and_crop(max_img_slice_bytes):
    """Test correctness of zoom_xy_and_crop, including low-mem case that causes slicing."""
    img = np.arange(10 * 10 * 10, dtype=np.uint16).reshape((10, 10, 10))
    actual = io_hdf5.zoom_xy_and_crop(img, 1.2, max_img_slice_bytes=max_img_slice_bytes)
    expected_fname = TESTDATA / 'zoom_xy_and_crop.npy'
    expected = np.load(expected_fname)
    np.testing.assert_equal(actual, expected)


@pytest.mark.parametrize('shape', [
    pytest.param((10, 10, 10), marks=pytest.mark.smoke),
    pytest.param((100, 100, 100), marks=pytest.mark.smoke),
    pytest.param((300, 300, 300), marks=pytest.mark.smoke),
    pytest.param((300, 1000, 1000)),
    pytest.param((300, 2048, 2048), marks=pytest.mark.slow(reason='22 seconds')),
])
def test_zoom_xy_and_crop_benchmark(benchmark, shape):
    """Test cases for exploring benchmarking at different sizes."""
    img = np.zeros(shape, dtype=np.uint16)
    actual = benchmark(io_hdf5.zoom_xy_and_crop, img, 1.1)
    expected = np.zeros(shape, dtype=np.uint16)
    np.testing.assert_equal(actual, expected)
