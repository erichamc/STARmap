"""Tests of deconvolution library."""
import numpy as np
import pytest
from scipy import ndimage
from trackpy import artificial

from starmap.reconstruction import preprocess
from starmap.utils import utils_lib

SPHERE = utils_lib.ellipsoid(10, 10, 10)

REWRITE_TESTDATA = False


@pytest.fixture(scope="module")
def psf():
    """Fixture to create a PSF for all tests in module."""
    data = np.zeros((5, 5, 5))
    data[1:-1, 1:-1, 1:-1] = 1
    return data


@pytest.fixture(scope="module")
def orig():
    """Fixture to create multi-round, multi-channel dataset containing barcoded dots."""
    shape = (50, 50, 50)
    pos = np.array([[25, 12, 12], [25, 12, 37], [25, 37, 12], [25, 37, 37]])
    return artificial.draw_spots(shape, pos, size=2)


@pytest.fixture(scope="module")
def img(orig, psf):
    """Fixture to create a convolved dataset."""
    psf /= psf.sum()
    return ndimage.convolve(orig.astype(np.float32), psf.astype(np.float32))


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk(testdata, orig, psf, img):
    """Verify the processing of one single chunk of the dataset."""
    actual = preprocess.preprocess_chunk(
        img, tophat_selem=None, tophat_filter_sigma=None, psf=psf, deconv_iters=35
    )
    testfile = testdata / "test_preprocess_chunk.npz"
    if REWRITE_TESTDATA:
        np.savez_compressed(testfile, expected=actual)
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_off(img):
    """Verify when preprocessing is completely off."""
    actual = preprocess.preprocess_chunk(
        img, tophat_selem=None, tophat_filter_sigma=None, psf=None, deconv_iters=35
    )
    np.testing.assert_equal(actual, img)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_subtract(testdata, orig, psf, img):
    """Verify the tophat transform removes background."""
    actual = preprocess.preprocess_chunk(
        img, tophat_selem=None, tophat_filter_sigma=None, psf=psf, deconv_iters=35
    )
    testfile = testdata / "test_preprocess_chunk_subtract.npz"
    if REWRITE_TESTDATA:
        np.savez_compressed(testfile, expected=actual)
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_tophat(testdata, orig, psf, img):
    """Verify the tophat transform removes background."""
    img = img + 100  # Add background, which tophat will remove
    actual = preprocess.preprocess_chunk(
        img, tophat_selem=SPHERE, tophat_filter_sigma=3.5, psf=psf, deconv_iters=35
    )
    testfile = testdata / "test_preprocess_chunk_tophat.npz"
    if REWRITE_TESTDATA:
        np.savez_compressed(testfile, expected=actual)
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_image(testdata, orig, psf, img):
    """Verify the processing of a full dataset."""
    actual = preprocess.preprocess_image(
        img,
        bg_subtract=None,
        tophat_selem=None,
        tophat_filter_sigma=None,
        deconv_psf=psf,
        deconv_iters=35,
    )
    testfile = testdata / "test_preprocess_image.npz"
    if REWRITE_TESTDATA:
        np.savez_compressed(testfile, expected=actual)
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
def test_preprocess_image_off(img):
    """Verify the processing of a full dataset."""
    actual = preprocess.preprocess_image(
        img,
        bg_subtract=None,
        tophat_selem=None,
        tophat_filter_sigma=None,
        deconv_psf=None,
        deconv_iters=35,
    )
    np.testing.assert_allclose(actual, img)


@pytest.mark.smoke
def test_preprocess_image_bg_subtract(img):
    """Verify the processing of a full dataset."""
    # Add 10 to image so that we don't have a problem with negative numbers.
    actual = preprocess.preprocess_image(
        img + 10,
        bg_subtract=2,
        tophat_selem=None,
        tophat_filter_sigma=None,
        deconv_psf=None,
        deconv_iters=35,
    )
    np.testing.assert_allclose(actual, img + 8)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_image_tophat_and_3dfilter(testdata, orig, psf, img):
    """Verify the tophat transform removes background."""
    img = img + 100  # Add background, which tophat will remove
    actual = preprocess.preprocess_image(
        img,
        bg_subtract=None,
        tophat_selem=SPHERE,
        tophat_filter_sigma=(1.2, 1.0, 1.0),
        deconv_psf=psf,
        deconv_iters=35,
    )
    testfile = testdata / "test_preprocess_image_tophat_and_3dfilter.npz"
    if REWRITE_TESTDATA:
        np.savez_compressed(testfile, expected=actual)
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)
