"""Tests of deconvolution library."""
import numpy as np
import pytest
from scipy import ndimage
from trackpy import artificial

from starmap import utils
from starmap.reconstruction import preprocess

SPHERE = utils.ellipsoid(10, 10, 10)


@pytest.fixture(scope="module")
def psf():
    """Fixture to create a PSF for all tests in module."""
    data = np.zeros((5, 5, 5), dtype=np.float64)
    data[1:-1, 1:-1, 1:-1] = 1
    return data / data.sum()


@pytest.fixture(scope="module")
def orig():
    """Fixture to create multi-round, multi-channel dataset containing barcoded dots."""
    shape = (50, 50, 50)
    pos = np.array([[25, 12, 12], [25, 12, 37], [25, 37, 12], [25, 37, 37]])
    return artificial.draw_spots(shape, pos, size=2).astype(np.float64)


@pytest.fixture(scope="module")
def img(orig, psf):
    """Fixture to create a convolved dataset."""
    return ndimage.convolve(orig, psf)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk(orig, psf, img):
    """Verify the processing of one single chunk of the dataset."""
    actual = preprocess.preprocess_chunk(
        img,
        psf,
        deconv_iters=35,
        tophat_selem=None,
        filter_sigma=None,
        bg_subtract=None,
    )
    np.testing.assert_allclose(actual, orig, atol=1)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_off(img):
    """Verify when preprocessing is completely off."""
    actual = preprocess.preprocess_chunk(
        img,
        None,
        deconv_iters=35,
        tophat_selem=None,
        filter_sigma=None,
        bg_subtract=None,
    )
    np.testing.assert_equal(actual, img)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_subtract(orig, psf, img):
    """Verify the tophat transform removes background."""
    img = img + 100  # Add background, which tophat will remove
    actual = preprocess.preprocess_chunk(
        img, psf, deconv_iters=35, tophat_selem=None, filter_sigma=1, bg_subtract=100
    )
    np.testing.assert_allclose(actual, orig, atol=1)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_tophat(orig, psf, img):
    """Verify the tophat transform removes background."""
    img = img + 100  # Add background, which tophat will remove
    actual = preprocess.preprocess_chunk(
        img, psf, deconv_iters=35, tophat_selem=SPHERE, filter_sigma=1, bg_subtract=None
    )
    np.testing.assert_allclose(actual, orig, atol=1)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_image(orig, psf, img):
    """Verify the processing of a full dataset."""
    actual = preprocess.preprocess_image(
        img,
        psf,
        deconv_iters=35,
        deconv_depth_psf_multiplier=1,
        tophat_selem=None,
        filter_sigma=None,
        bg_subtract=None,
    )
    np.testing.assert_allclose(actual, orig, atol=1)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_image_tophat_and_3dfilter(orig, psf, img):
    """Verify the tophat transform removes background."""
    img = img + 100  # Add background, which tophat will remove
    actual = preprocess.preprocess_image(
        img,
        psf,
        deconv_iters=35,
        deconv_depth_psf_multiplier=1,
        tophat_selem=SPHERE,
        filter_sigma=(1, 1, 1),
        bg_subtract=None,
    )
    np.testing.assert_allclose(actual, orig, atol=1)
