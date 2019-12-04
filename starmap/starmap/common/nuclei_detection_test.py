"""End-to-end tests for nuclei_detection module."""

import numpy as np
from skimage import draw
import pytest

from . import nuclei_detection as nd


@pytest.fixture(name='detection_image')
def fixture_detection_image():
    """Basic 3-d image with a sphere in the middle."""
    np.random.seed(42)
    img_size = (16, 16, 16)
    noise_sigma = 4
    img = np.zeros(img_size)
    img[4:11, 4:11, 4:11] = 12 * draw.ellipsoid(2, 2, 2)
    img += np.random.normal(0, noise_sigma, size=img_size)
    return img


def test_run_otsu(detection_image):
    """Verify the basic OTSU algorithm runs end-to-end."""
    params = {
        'nuclei_detection_median_filter_size_xy': 2,
        'nuclei_detection_median_filter_size_z': 2,
        'nuclei_detection_gaussian_filter_sigma_xy': 2,
        'nuclei_detection_gaussian_filter_sigma_z': 2,
        'nuclei_detection_threshold_method': 'otsu',
        'nuclei_detection_fill_volume': 32,
    }
    _, nuclei, threshold_lo, threshold_hi = nd.run(detection_image, params)
    assert np.count_nonzero(nuclei) == 1763
    assert threshold_lo == threshold_hi
    assert threshold_lo == pytest.approx(-0.18, abs=0.01)


def test_run_sigma_clipped(detection_image):
    """Verify the basic sigma-clipping algorithm runs end-to-end."""
    params = {
        'nuclei_detection_median_filter_size_xy': 2,
        'nuclei_detection_median_filter_size_z': 2,
        'nuclei_detection_gaussian_filter_sigma_xy': 2,
        'nuclei_detection_gaussian_filter_sigma_z': 2,
        'nuclei_detection_threshold_method': 'sigma_clipped',
        'nuclei_detection_clip_sigma': 2,
        'nuclei_detection_fill_volume': 32,
    }
    _, nuclei, threshold_lo, threshold_hi = nd.run(detection_image, params)
    assert np.count_nonzero(nuclei) == 554
    assert threshold_lo == threshold_hi
    assert threshold_lo == pytest.approx(-0.16, abs=0.01)


def test_run_sigma_clipped_hysteresis(detection_image):
    """Verify the basic sigma-clipping algorithm w/hysteresis runs end-to-end."""
    params = {
        'nuclei_detection_median_filter_size_xy': 2,
        'nuclei_detection_median_filter_size_z': 2,
        'nuclei_detection_gaussian_filter_sigma_xy': 2,
        'nuclei_detection_gaussian_filter_sigma_z': 2,
        'nuclei_detection_threshold_method': 'sigma_clipped_hysteresis',
        'nuclei_detection_clip_sigma': 2,
        'nuclei_detection_hysteresis_lo_sigma': 1,
        'nuclei_detection_hysteresis_hi_sigma': 3,
        'nuclei_detection_fill_volume': 32,
    }
    _, nuclei, threshold_lo, threshold_hi = nd.run(detection_image, params)
    assert np.count_nonzero(nuclei) == 1131
    assert threshold_lo == pytest.approx(-0.17, abs=0.01)
    assert threshold_hi == pytest.approx(-0.14, abs=0.01)
