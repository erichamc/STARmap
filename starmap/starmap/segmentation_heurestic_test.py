"""Tests for segmentation.py module."""
import numpy as np
from skimage import filters
import pytest

from starmap import segmentation_heurestic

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


HEURESTIC_TEST_PARAMS = 'touching, max_method, metric, expected1, expected2'
HEURESTIC_TESTS = [
    (False, 'region_max', 'data', 125, 125),
    (True, 'region_max', 'data', 333, 345),
    (False, 'local_max', 'data', 125, 125),
    (True, 'local_max', 'data', 333, 345),
    (False, 'local_max', 'distance', 125, 125),
]


@pytest.mark.smoke
@pytest.mark.parametrize(HEURESTIC_TEST_PARAMS, HEURESTIC_TESTS)
def test_segment_heurestic(image, touching, max_method, metric, expected1, expected2):
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""

    # Note that dask arrays are not mutable, so we have to initially create the mask in numpy.
    mask = np.zeros(image.shape, dtype=np.bool)
    if touching:
        mask[2:9, 2:9, 2:9] = True
        mask[7:14, 7:14, 7:14] = True
    else:
        mask[2:7, 2:7, 2:7] = True
        mask[9:14, 9:14, 9:14] = True

    filter_size = 0
    gaussian_size = 0
    footprint = np.ones([5, 5, 5])
    connectivity = 4

    result = segmentation_heurestic.segment_heurestic(image,
                                                      mask,
                                                      filter_size,
                                                      gaussian_size,
                                                      max_method,
                                                      footprint,
                                                      metric,
                                                      connectivity,
                                                      depth=0)
    assert np.max(result) == 2
    assert np.count_nonzero(result == 1) == expected1
    assert np.count_nonzero(result == 2) == expected2
