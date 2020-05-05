"""Tests for segmentation.py module."""
import dask.array as da
import numpy as np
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

    image = filters.gaussian(image, sigma=3)
    return da.from_array(image)


WATERSHED_TEST_PARAMS = 'touching, max_method, expected1, expected2'
WATERSHED_TESTS = [
    (False, 'region_max', 125, 125),
    (True, 'region_max', 333, 345),
    (False, 'local_max', 125, 125),
    (True, 'local_max', 333, 345),
]


@pytest.mark.parametrize(WATERSHED_TEST_PARAMS, WATERSHED_TESTS)
def test_watershed(image, touching, max_method, expected1, expected2):
    """Verify the basic watershed algorithm using background distance and skimage runs end-to-end."""

    # Note that dask arrays are not mutable, so we have to initially create the mask in numpy.
    mask = np.zeros(image.shape, dtype=np.bool)
    if touching:
        mask[2:9, 2:9, 2:9] = True
        mask[7:14, 7:14, 7:14] = True
    else:
        mask[2:7, 2:7, 2:7] = True
        mask[9:14, 9:14, 9:14] = True
    mask = da.from_array(mask, chunks=image.chunks)

    footprint = np.ones([5, 5, 5])
    connectivity = 4

    result = segmentation.segment(image, mask, max_method, footprint, connectivity)
    assert np.max(result) == 2
    assert np.count_nonzero(result == 1) == expected1
    assert np.count_nonzero(result == 2) == expected2
