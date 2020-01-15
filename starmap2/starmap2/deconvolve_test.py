"""Tests of deconvolution library."""

import dask.array as da
import numpy as np

from . import deconvolve


def test_deconvolve_chunk():
    chunk = np.zeros((1, 4, 8, 8, 8))
    psf = np.zeros((4, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk(chunk, psf, iters=2)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_chunk_in_process():
    chunk = np.zeros((1, 4, 8, 8, 8))
    psf = np.zeros((4, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk_in_process(chunk, psf, iters=2)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_stack():
    arr = da.zeros((2, 4, 8, 8, 8))
    psfs = np.zeros((4, 2, 2, 2))
    actual = deconvolve.deconvolve_stack(arr, psfs, iters=2)
    np.testing.assert_array_equal(actual.compute(num_workers=1), arr)
