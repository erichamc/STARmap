"""Tests for io_hdf5_test.py module."""
import pathlib

import numpy as np
import pytest

from starmap import io_hdf5

TESTDATA = pathlib.Path(__file__).parent / "testdata"


@pytest.mark.smoke
@pytest.mark.parametrize("max_img_slice_bytes", [6e8, 1500])
def test_zoom_xy_and_crop(max_img_slice_bytes):
    """Test correctness of zoom_xy_and_crop, including low-mem case that causes slicing."""
    img = np.arange(10 * 10 * 10, dtype=np.uint16).reshape((10, 10, 10))
    actual = io_hdf5.zoom_xy_and_crop(img, 1.2, max_img_slice_bytes=max_img_slice_bytes)
    expected_fname = TESTDATA / "zoom_xy_and_crop.npy"
    expected = np.load(expected_fname)
    np.testing.assert_equal(actual, expected)


@pytest.mark.parametrize(
    "shape",
    [
        pytest.param((10, 10, 10), marks=pytest.mark.smoke),
        pytest.param((100, 100, 100), marks=pytest.mark.smoke),
        pytest.param((300, 300, 300), marks=pytest.mark.smoke),
        pytest.param((300, 1000, 1000)),
        pytest.param((300, 2048, 2048), marks=pytest.mark.slow(reason="22 seconds")),
    ],
)
def test_zoom_xy_and_crop_benchmark(benchmark, shape):
    """Test cases for exploring benchmarking at different sizes."""
    img = np.zeros(shape, dtype=np.uint16)
    actual = benchmark(io_hdf5.zoom_xy_and_crop, img, 1.1)
    expected = np.zeros(shape, dtype=np.uint16)
    np.testing.assert_equal(actual, expected)


@pytest.mark.slow
@pytest.mark.parametrize(
    "shape, zoom_xy, pixel_rescale_xy, pixel_step_z, expected_shape",
    [
        (None, None, None, None, (56, 2048, 2048)),
        ((24, 60, 60), None, None, None, (24, 60, 60)),
        (None, None, 1.6, None, (56, 1280, 1280)),
        (None, None, None, 2, (28, 2048, 2048)),
        ((24, 60, 60), None, 1.2, None, (24, 50, 50)),
        ((24, 60, 60), None, 1.2, 3, (8, 50, 50)),
    ],
)
@pytest.mark.bigdata
def test_read_hdf5(
    testdata_big, shape, zoom_xy, pixel_rescale_xy, pixel_step_z, expected_shape
):
    filename = (
        testdata_big
        / "models_test"
        / "testacq"
        / "testacq_round0_2020-02-03_14.16.23_F00.ims"
    )
    group = "DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data"
    result = io_hdf5.read_hdf5(
        str(filename), group, shape, zoom_xy, pixel_rescale_xy, pixel_step_z
    )
    assert result.shape == expected_shape
