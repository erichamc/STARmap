import pathlib

import numpy as np
import pytest

from starmap.reconstruction import rescaling


@pytest.mark.smoke
def test_rescale_image_xyz():
    """Test rescaling of image."""
    image = 100 * np.arange(4 * 4 * 4, dtype=np.uint16).reshape((4, 4, 4))
    actual = rescaling.rescale_image(
        image, zoom_xy=None, pixel_rescale_xy=2, pixel_step_z=2
    )
    expected = np.array([[[250, 450], [1050, 1250]], [[3450, 3650], [4250, 4450]]])
    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == np.float32


@pytest.mark.smoke
def test_rescale_image_xy_float():
    """Test rescaling of image."""
    image = 100 * np.arange(2 * 3 * 3, dtype=np.uint16).reshape((2, 3, 3))
    actual = rescaling.rescale_image(
        image, zoom_xy=None, pixel_rescale_xy=1.5, pixel_step_z=None
    )
    expected = np.array([[[35, 217], [583, 765]], [[935, 1117], [1483, 1665]]])
    np.testing.assert_allclose(actual, expected, atol=1)
    assert actual.dtype == np.float32


@pytest.mark.smoke
@pytest.mark.gpu
@pytest.mark.parametrize("max_img_slice_bytes", [6e8, 1500])
def test_zoom_xy_and_crop(max_img_slice_bytes):
    """Test correctness of zoom_xy_and_crop, including low-mem case that causes slicing."""
    img = np.arange(10 * 10 * 10, dtype=np.uint16).reshape((10, 10, 10))
    actual = rescaling.zoom_xy_and_crop(
        img, 1.2, max_img_slice_bytes=max_img_slice_bytes
    )
    expected_fname = pathlib.Path(__file__).parent / "testdata" / "zoom_xy_and_crop.npy"
    expected = np.load(expected_fname)
    np.testing.assert_equal(actual, expected)


@pytest.mark.gpu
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
    actual = benchmark(rescaling.zoom_xy_and_crop, img, 1.1)
    expected = np.zeros(shape, dtype=np.uint16)
    np.testing.assert_equal(actual, expected)
