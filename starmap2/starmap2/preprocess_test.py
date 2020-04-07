"""Tests of deconvolution library."""

import dask.array as da
import numpy as np
import pytest
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from . import preprocess

SPHERE = preprocess.ellipsoid(10, 10, 10)
IMG_COORDS = ('round', 'channel', 'z', 'y', 'x')
PSF_COORDS = ('wavelength_nm', 'z', 'y', 'x')


@pytest.fixture(name='psf')
def fixture_psf():
    psf0 = np.ones((5, 5, 5), dtype=np.float)
    psf0 /= psf0.sum()

    psf1 = np.zeros((5, 5, 5), dtype=np.float)
    psf1[1:-1, 1:-1, 1:-1] = 1
    psf1 /= psf1.sum()

    return np.stack([psf0, psf1])


@pytest.fixture(name='orig')
def fixture_orig(random):  # pylint: disable=unused-argument
    """Fixture to create rounds of a dataset containing barcoded dots."""
    shape = (50, 50, 50)
    pos = artificial.gen_nonoverlapping_locations(shape, count=4, separation=5, margin=10)
    # Different dots appear in different rounds/channels.
    # Name implies imgRC, where R=round and C=channel
    img00 = artificial.draw_spots(shape, pos[np.array([0, 1])], size=2)
    img01 = artificial.draw_spots(shape, pos[np.array([2, 3])], size=3)
    img10 = artificial.draw_spots(shape, pos[np.array([0, 2])], size=4)
    img11 = artificial.draw_spots(shape, pos[np.array([1, 3])], size=5)
    return np.stack([[img00, img01], [img10, img11]]).astype(np.float)


@pytest.fixture(name='img')
def fixture_img(orig, psf):
    img = np.empty_like(orig)
    for rnd in range(orig.shape[0]):
        for chn in range(orig.shape[1]):
            img[rnd, chn] = ndimage.convolve(orig[rnd, chn], psf[chn])
    return img


def wrap_xr(arr, coords):
    coords = [(c, range(s)) for c, s in zip(coords, arr.shape)]
    return xr.DataArray(da.from_array(arr), coords=coords)


def test_preprocess_chunk(orig, psf, img):
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img, psf, deconv_iters=35)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


def test_preprocess_chunk_tophat(orig, psf, img):
    img += 100  # Add background, which tophat will remove
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img, psf, deconv_iters=35, tophat_selem=SPHERE, filter_sigma=1)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


def test_preprocess(orig, psf, img):
    orig = wrap_xr(orig, IMG_COORDS)
    psf = wrap_xr(psf, PSF_COORDS)
    img = wrap_xr(img, IMG_COORDS)
    actual = preprocess.preprocess(img, psf, chunk_xy=25, deconv_iters=35)
    np.testing.assert_allclose(actual.values, orig.values, atol=3)


def test_preprocess_tophat(orig, psf, img):
    img += 100  # Add background, which tophat will remove
    orig = wrap_xr(orig, IMG_COORDS)
    psf = wrap_xr(psf, PSF_COORDS)
    img = wrap_xr(img, IMG_COORDS)
    actual = preprocess.preprocess(img, psf, chunk_xy=25, deconv_iters=35, tophat_selem=SPHERE, filter_sigma=1)
    xr.testing.assert_allclose(actual, orig, atol=2)
