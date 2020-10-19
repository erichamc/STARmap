"""Tests of deconvolution library."""

import dask.array as da
import numpy as np
import pytest
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from starmap import preprocess
from starmap import utils

SPHERE = utils.ellipsoid(10, 10, 10)
IMG_COORDS = ('round', 'channel', 'z', 'y', 'x')
PSF_COORDS = ('channel', 'z', 'y', 'x')


def wrap_xr(arr, coords):
    """Create a xarray.DataArray from an numpy.array."""
    coords = [(c, range(s)) for c, s in zip(coords, arr.shape)]
    return xr.DataArray(da.from_array(arr), coords=coords, name='counts')


@pytest.fixture(name='psf')
def fixture_psf():
    """Fixture to create a 2-channel PSF as 2 different size cubes."""
    psf0 = np.ones((5, 5, 5), dtype=np.float)
    psf0 /= psf0.sum()

    psf1 = np.zeros((5, 5, 5), dtype=np.float)
    psf1[1:-1, 1:-1, 1:-1] = 1
    psf1 /= psf1.sum()

    return wrap_xr(np.stack([psf0, psf1]), PSF_COORDS)


@pytest.fixture(name='orig')
def fixture_orig():
    """Fixture to create multi-round, multi-channel dataset containing barcoded dots."""
    shape = (50, 50, 50)

    pos = np.array([[25, 12, 12], [25, 12, 37], [25, 37, 12], [25, 37, 37]])
    # Different dots appear in different rounds/channels.
    # Name implies imgRC, where R=round and C=channel
    img00 = artificial.draw_spots(shape, pos[np.array([0, 1])], size=2)
    img01 = artificial.draw_spots(shape, pos[np.array([2, 3])], size=3)
    img10 = artificial.draw_spots(shape, pos[np.array([0, 2])], size=4)
    img11 = artificial.draw_spots(shape, pos[np.array([1, 3])], size=5)
    return wrap_xr(np.stack([[img00, img01], [img10, img11]]).astype(np.float), IMG_COORDS)


@pytest.fixture(name='img')
def fixture_img(orig, psf):
    """Fixture to create a convolved dataset."""
    img = np.empty_like(orig)
    for rnd in range(orig.shape[0]):
        for chn in range(orig.shape[1]):
            img[rnd, chn] = ndimage.convolve(orig[rnd, chn], psf[chn])
    return wrap_xr(img, IMG_COORDS)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk(orig, psf, img):
    """Verify the processing of one single chunk of the dataset."""
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img,
                                         psf,
                                         deconv_iters=35,
                                         tophat_selem=None,
                                         filter_sigma=None,
                                         bg_subtract=None)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_nothing(img):
    """Verify the processing of one single chunk of the dataset."""
    img = img[0:1, 0:1]
    actual = preprocess.preprocess_chunk(img,
                                         None,
                                         deconv_iters=35,
                                         tophat_selem=None,
                                         filter_sigma=None,
                                         bg_subtract=None)
    np.testing.assert_equal(actual, img[0:1, 0:1])


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_subtract(orig, psf, img):
    """Verify the tophat transform removes background."""
    img += 100  # Add background, which tophat will remove
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img, psf, deconv_iters=35, tophat_selem=None, filter_sigma=1, bg_subtract=100)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_chunk_tophat(orig, psf, img):
    """Verify the tophat transform removes background."""
    img += 100  # Add background, which tophat will remove
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img,
                                         psf,
                                         deconv_iters=35,
                                         tophat_selem=SPHERE,
                                         filter_sigma=1,
                                         bg_subtract=None)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


@pytest.mark.gpu
def test_preprocess(orig, psf, img):
    """Verify the processing of a full dataset."""
    img = img.chunk({'y': 25, 'x': 25})
    actual = preprocess.preprocess(img,
                                   psf,
                                   deconv_iters=35,
                                   deconv_depth_psf_multiplier=1,
                                   tophat_selem=None,
                                   filter_sigma=None,
                                   bg_subtract=None)
    np.testing.assert_allclose(actual, orig, atol=3)


@pytest.mark.gpu
def test_preprocess_tophat_and_3dfilter(orig, psf, img):
    """Verify the tophat transform removes background."""
    img += 100  # Add background, which tophat will remove
    img = img.chunk({'y': 25, 'x': 25})
    actual = preprocess.preprocess(img,
                                   psf,
                                   deconv_iters=35,
                                   deconv_depth_psf_multiplier=1,
                                   tophat_selem=SPHERE,
                                   filter_sigma=(1, 1, 1),
                                   bg_subtract=None)
    np.testing.assert_allclose(actual, orig, atol=3)
