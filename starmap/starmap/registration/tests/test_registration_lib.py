"""Tests for registration.py"""
import dask
import dask.array as da
import numpy as np
import pytest
import tifffile
from dask.array.utils import assert_eq

from starmap.registration import registration_lib


@pytest.fixture(autouse=True)
def dask_sync():
    with dask.config.set(scheduler="synchronous"):
        yield


@pytest.mark.smoke
@pytest.mark.gpu
@pytest.mark.parametrize(
    "upsample_factor,expected_shift",
    [(1, (-3, 22, -13)), (10, (-3.1, 22.4, -13.3)), (100, (-3.14, 22.41, -13.31))],
)
def test_calculate_shifts_chunk(
    benchmark, testdata_big, upsample_factor, expected_shift
):
    chunk_base = tifffile.imread(testdata_big / "cells.tiff")
    # shift = (3.19, -22.42, 13.32)
    chunk = tifffile.imread(testdata_big / "cells_shifted.tiff")

    actual = benchmark(
        registration_lib.calculate_shifts_chunk, chunk_base, chunk, upsample_factor
    )
    expected = np.array(expected_shift).reshape((1, 1, 1, 3))
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
def test_apply_shifts_zeros(testdata):
    data_np = tifffile.imread(testdata / "brain.tiff")
    data = da.asarray(data_np, chunks=128)
    shifts = np.array([[[[[0, 0, 0], [0, 0, 0]], [[0, 0, 0], [0, 0, 0]]]]])
    actual = registration_lib.apply_shifts(data, shifts, depth=(0, 10, 10))
    assert_eq(actual, data_np)


@pytest.mark.smoke
def test_apply_shifts(testdata):
    data_np = tifffile.imread(testdata / "brain.tiff")
    data = da.asarray(data_np, chunks=128)
    shifts = np.array([[[[[0, 50, 0], [0, 50, 50]], [[0, 50, 0], [0, 50, 50]]]]])
    actual = registration_lib.apply_shifts(data, shifts, depth=(0, 60, 60))
    expected = tifffile.imread(testdata / "apply_shifts.tiff")
    assert_eq(actual, expected, atol=1)
