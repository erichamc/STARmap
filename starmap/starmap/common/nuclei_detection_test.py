"""End-to-end tests for nuclei_segmentation module."""

import numpy as np
from skimage import draw
import pytest

from . import nuclei_detection as nd


@pytest.fixture(name='image')
def test_image():
    """Basic 3-d image with a sphere in the middle."""
    np.random.seed(42)
    img_size = (16, 16, 16)
    noise_sigma = 4
    img = np.zeros(img_size)
    img[4:11, 4:11, 4:11] = 3 * noise_sigma * draw.ellipsoid(2, 2, 2)
    img += np.random.normal(0, noise_sigma, size=img_size)
    return img


def test_run_otsu(image):
    """Verify the basic OTSU algorithm runs end-to-end."""
    params = {
        'nuc_seg_median_filter_size': 2,
        'nuc_seg_gaussian_filter_sigma': 2,
        'nuc_seg_threshold_method': 'otsu',
        'nuc_seg_fill_radius': 2,
    }
    result = nd.run(image, params)
    assert np.count_nonzero(result) == 1763


def test_run_sigma_clipped(image):
    """Verify the basic sigma-clipping algorithm runs end-to-end."""
    params = {
        'nuc_seg_median_filter_size': 2,
        'nuc_seg_gaussian_filter_sigma': 2,
        'nuc_seg_threshold_method': 'sigma_clipped',
        'nuc_seg_clip_sigma': 2,
        'nuc_seg_fill_radius': 2,
    }
    result = nd.run(image, params)
    assert np.count_nonzero(result) == 554


def test_run_sigma_clipped_hysteresis(image):
    """Verify the basic sigma-clipping algorithm w/hysteresis runs end-to-end."""
    params = {
        'nuc_seg_median_filter_size': 2,
        'nuc_seg_gaussian_filter_sigma': 2,
        'nuc_seg_threshold_method': 'sigma_clipped_hysteresis',
        'nuc_seg_clip_sigma': 2,
        'nuc_seg_hysteresis_lo_sigma': 1,
        'nuc_seg_hysteresis_hi_sigma': 3,
        'nuc_seg_fill_radius': 2,
    }
    result = nd.run(image, params)
    assert np.count_nonzero(result) == 1131
