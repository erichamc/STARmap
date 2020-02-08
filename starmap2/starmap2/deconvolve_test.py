"""Tests of deconvolution library."""

import dask.array as da
import numpy as np

from . import deconvolve


def test_deconvolve_chunk():
    chunk = np.zeros((2, 8, 8, 8))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk(chunk, psf, iters=2, xy_size=4)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_chunk_in_process():
    chunk = np.zeros((2, 8, 8, 8))
    psf = np.zeros((2, 2, 2, 2))
    actual = deconvolve.deconvolve_chunk_in_process(chunk, psf, iters=2, xy_size=4)
    np.testing.assert_array_equal(actual, chunk)


def test_deconvolve_stack():
    zeros = da.zeros((2, 8, 50, 50))
    arr = {0: zeros, 1: zeros}
    psfs = np.zeros((2, 4, 4, 4))
    actual = deconvolve.deconvolve_stack(arr, psfs, iters=2, xy_size=16, xy_num=2)
    np.testing.assert_array_equal(actual[0].compute(num_workers=1), zeros)
    np.testing.assert_array_equal(actual[1].compute(num_workers=1), zeros)
