"""Tests of deconvolution library."""

import dask.array as da
import numpy as np
import xarray as xr

from . import preprocess

SPHERE = preprocess.ellipsoid(1, 1, 1)


def create_arr(shape):
    if len(shape) == 5:
        coords = ['round', 'channel', 'z', 'y', 'x']
    elif len(shape) == 4:
        coords = ['channel', 'z', 'y', 'x']
    coords = [(c, range(s)) for c, s in zip(coords, shape)]
    return xr.DataArray(da.from_array(np.zeros(shape)), coords=coords)


def test_preprocess_chunk():
    chunk = np.zeros((1, 1, 8, 8, 8))
    psf = np.zeros((1, 2, 2, 2))
    actual = preprocess.preprocess_chunk(chunk, psf, deconv_iters=2)
    np.testing.assert_array_equal(actual, chunk)


def test_preprocess_chunk_tophat():
    chunk = np.zeros((1, 1, 8, 8, 8))
    psf = np.zeros((1, 2, 2, 2))
    actual = preprocess.preprocess_chunk(chunk, psf, deconv_iters=2, tophat_selem=SPHERE, filter_sigma=1)
    np.testing.assert_array_equal(actual, chunk)


def test_preprocess():
    data = create_arr((2, 2, 8, 8, 8))
    psf = create_arr((2, 4, 4, 4))
    actual = preprocess.preprocess(data, psf, chunk_xy=4, deconv_iters=2)
    xr.testing.assert_equal(actual, data)


def test_preprocess_tophat():
    data = create_arr((2, 2, 8, 8, 8))
    psf = create_arr((2, 4, 4, 4))
    actual = preprocess.preprocess(data, psf, chunk_xy=4, deconv_iters=2, tophat_selem=SPHERE, filter_sigma=1)
    xr.testing.assert_equal(actual, data)
