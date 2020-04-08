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


def test_preprocess_chunk(orig, psf, img):
    """Verify the processing of one single chunk of the dataset."""
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img, psf, deconv_iters=35)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


def test_preprocess_chunk_tophat(orig, psf, img):
    """Verify the tophat transform removes background."""
    img += 100  # Add background, which tophat will remove
    img = img[0:1, 0:1]
    psf = psf[0:1]
    actual = preprocess.preprocess_chunk(img, psf, deconv_iters=35, tophat_selem=SPHERE, filter_sigma=1)
    np.testing.assert_allclose(actual, orig[0:1, 0:1], atol=2)


def test_preprocess(orig, psf, img):
    """Verify the processing of a full dataset."""
    actual = preprocess.preprocess(img, psf, chunk_xy=25, deconv_iters=35, deconv_depth_psf_multiplier=1)
    np.testing.assert_allclose(actual, orig, atol=3)


def test_preprocess_tophat(orig, psf, img):
    """Verify the tophat transform removes background."""
    img += 100  # Add background, which tophat will remove
    actual = preprocess.preprocess(img,
                                   psf,
                                   chunk_xy=25,
                                   deconv_iters=35,
                                   deconv_depth_psf_multiplier=1,
                                   tophat_selem=SPHERE,
                                   filter_sigma=1)
    np.testing.assert_allclose(actual, orig, atol=3)


def test_preprocess_slice(orig, psf, img):
    """Verify that processing a slice of the dataset leaves unprocessed data the same."""
    actual = preprocess.preprocess_slice(img,
                                         rounds=[0],
                                         channels=[1],
                                         psf=psf[1:2],
                                         chunk_xy=25,
                                         deconv_iters=35,
                                         deconv_depth_psf_multiplier=1)

    # Merge returns a full dataset, but we just want it's single varible: `counts`.
    ds_expected = xr.merge([
        img.sel(round=[0], channel=[0]),
        orig.sel(round=[0], channel=[1]),
        img.sel(round=[1], channel=[0]),
        img.sel(round=[1], channel=[1])
    ])
    expected = ds_expected.counts

    np.testing.assert_allclose(actual, expected, atol=3)
