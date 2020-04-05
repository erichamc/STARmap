"""Tests of deconvolution library."""

import dask.array as da
import numpy as np

from . import deconvolve


def test_deconvolve_chunk():
    chunk = np.zeros((2, 8, 8, 8))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk(chunk, psf, iters=2)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_chunk_tophat():
    chunk = np.zeros((2, 8, 8, 8))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk(chunk,
                                         psf,
                                         iters=2,
                                         tophat_selem=deconvolve.ellipsoid(1, 1, 1),
                                         filter_sigma=1)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_round():
    chunk = da.from_array(np.zeros((2, 8, 8, 8)))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_round(chunk, psf, iters=2)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_round_tophat():
    chunk = da.from_array(np.zeros((2, 8, 8, 8)))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_round(chunk,
                                         psf,
                                         iters=2,
                                         tophat_selem=deconvolve.ellipsoid(1, 1, 1),
                                         filter_sigma=1)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_dataset():
    zeros = da.from_array(np.zeros((2, 8, 8, 8)))
    arr = {0: zeros, 1: zeros}
    psfs = np.zeros((2, 4, 4, 4))
    actual = deconvolve.deconvolve_dataset(arr, psfs, iters=2)
    np.testing.assert_array_equal(actual[0].compute(num_workers=1), zeros)
    np.testing.assert_array_equal(actual[1].compute(num_workers=1), zeros)
