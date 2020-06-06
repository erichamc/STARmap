"""Tests for segmentation.py module."""
import numpy as np
from scipy import ndimage
from skimage import filters
import pytest

from . import segmentation

TEST_IMAGE_SIZE = 16


@pytest.fixture(name='image')
def fixture_image():
    """3-d cube with a Gaussian blobs in oppposing corners."""
    np.random.seed(42)
    img_size = (TEST_IMAGE_SIZE, TEST_IMAGE_SIZE, TEST_IMAGE_SIZE)
    image = np.random.poisson(lam=1, size=img_size)
    nuclei = [(20, 3.5, 1), (20, 11.5, 1)]
    for height, coord, sigma in nuclei:
        mean = np.full(3, coord)
        cov = np.diagflat((sigma, sigma, sigma))
        num_samples = np.ceil(height * np.power(2 * np.pi * sigma * sigma, 1.5)).astype(np.int)
        samples = np.random.multivariate_normal(mean, cov, num_samples).astype(np.int)
        for sample in samples:
            if sample.max() < 16:
                image[sample[0], sample[1], sample[2]] += 1

    return filters.gaussian(image, sigma=3)


WATERSHED_TEST_PARAMS = 'touching, max_method, metric, expected1, expected2'
WATERSHED_TESTS = [
    (False, 'region_max', 'data', 125, 125),
    (True, 'region_max', 'data', 333, 345),
    (False, 'local_max', 'data', 125, 125),
    (True, 'local_max', 'data', 333, 345),
    (False, 'local_max', 'distance', 125, 125),
]


@pytest.mark.parametrize(WATERSHED_TEST_PARAMS, WATERSHED_TESTS)
def test_watershed(image, touching, max_method, metric, expected1, expected2):
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""

    # Note that dask arrays are not mutable, so we have to initially create the mask in numpy.
    mask = np.zeros(image.shape, dtype=np.bool)
    if touching:
        mask[2:9, 2:9, 2:9] = True
        mask[7:14, 7:14, 7:14] = True
    else:
        mask[2:7, 2:7, 2:7] = True
        mask[9:14, 9:14, 9:14] = True

    footprint = np.ones([5, 5, 5])
    connectivity = 4

    for depth in [0, 2]:
        result = segmentation.segment(image, mask, max_method, footprint, metric, connectivity, depth=depth)
        assert np.max(result) == 2, 'depth=%s' % depth
        assert np.count_nonzero(result == 1) == expected1, 'depth=%s' % depth
        assert np.count_nonzero(result == 2) == expected2, 'depth=%s' % depth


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
    actual = segmentation.constant_dilation(data, footprint, iterations=2)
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
