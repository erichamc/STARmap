"""Common pytest fixtures for tests."""

import numpy as np
import pytest
from skimage import filters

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

    return image


@pytest.fixture(name='smoothed_image')
def fixture_smoothed_image(image):
    """Smoothed version of fixture_image."""
    return filters.gaussian(image, sigma=3)


@pytest.fixture(name='voxel_size')
def fixture_voxel_size():
    """Basic voxel dimensions for testing."""
    return np.array([1, 1, 1], dtype=np.float)
