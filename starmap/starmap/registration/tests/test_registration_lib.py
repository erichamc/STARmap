"""Tests for registration.py"""
import dask
import numpy as np
import pytest
import tifffile
from dask.array.utils import assert_eq
from scipy import ndimage

from starmap.registration import registration_lib


@pytest.fixture(autouse=True)
def dask_sync():
    with dask.config.set(scheduler="synchronous"):
        yield


@pytest.mark.smoke
@pytest.mark.gpu
@pytest.mark.parametrize(
    "upsample_factor,expected_shift",
    [(1, (-3, 22, -13)), (10, (-3.2, 22.4, -13.3)), (100, (-3.19, 22.42, -13.32))],
)
def test_calculate_shifts_chunk(
    benchmark, testdata_big, upsample_factor, expected_shift
):
    chunk_base = tifffile.imread(testdata_big / "registration" / "cells.tiff")
    # shift = (3.19, -22.42, 13.32)
    chunk = tifffile.imread(testdata_big / "registration" / "cells_shifted.tiff")

    actual = benchmark(
        registration_lib.calculate_shifts_chunk, chunk_base, chunk, upsample_factor
    )
    expected = np.array(expected_shift).reshape((1, 1, 1, 3))
    np.testing.assert_allclose(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_apply_shifts():
    data = np.arange(16).reshape((2, 2, 2, 2))
    shifts = np.array([[0, 1, 0], [-1, 0, 0]]).reshape((2, 1, 1, 1, 3))
    actual = registration_lib.apply_shifts(data, shifts, depth=(1, 1, 1))

    expected = np.array(
        [
            [[[0, 1], [0, 1]], [[4, 5], [4, 5]]],
            [[[12, 13], [14, 15]], [[12, 13], [14, 15]]],
        ]
    )

    assert_eq(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_apply_shift_chunk(benchmark, testdata_big):
    data = tifffile.imread(testdata_big / "registration" / "cells.tiff")
    shift = [2.2, -1.1, 3.2]
    expected = ndimage.shift(data, shift)

    data = data[None]
    expected = expected[None]
    # Expected to have size=1 z/y/x dimensions.
    shift = np.array(shift).reshape((1, 1, 1, 1, 3))

    actual = benchmark(registration_lib.apply_shift_chunk, data, shift)
    np.testing.assert_allclose(actual, expected)
