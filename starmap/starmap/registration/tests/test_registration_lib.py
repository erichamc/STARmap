"""Tests for registration.py"""
import pathlib

import numpy as np
import pytest
import tifffile
import xarray as xr
from scipy import ndimage

from starmap.registration import registration_lib

TESTDATA = pathlib.Path(__file__).parent / "testdata"


@pytest.mark.smoke
@pytest.mark.gpu
@pytest.mark.bigdata
@pytest.mark.parametrize(
    "upsample_factor,expected_shift",
    [
        (1, (-3, 22, -13)),
        (10, (-3.2, 22.4, -13.3)),
        (100, (-3.19, 22.42, -13.32)),
    ],
)
def test_calculate_shifts_chunk(
    benchmark, testdata_big, upsample_factor, expected_shift
):
    chunk_base = tifffile.imread(testdata_big / "cells.tiff")
    chunk = tifffile.imread(
        testdata_big / "cells_shifted.tiff"
    )  # shift = (3.19, -22.42, 13.32)

    actual = benchmark(
        registration_lib.calculate_shifts_chunk, chunk_base, chunk, upsample_factor
    )
    expected = np.array(expected_shift).reshape((1, 1, 1, 3))

    np.testing.assert_allclose(actual[..., :3], expected)  # shift
    np.testing.assert_allclose(actual[..., 3], 0.1, atol=0.1)  # error
    np.testing.assert_allclose(actual[..., 4], 0, atol=1e-3)  # diffphase


@pytest.mark.smoke
def test_combine_shifts():
    # NOTE: Some chunk dimensions are not aligned to test that those
    #       dimensions are trimmed.
    dims = ["channel", "z_chunk", "y_chunk", "x_chunk", "shift"]
    shifts_stain = create_array((5, 2, 1, 1, 3), dims)
    shifts_comb = 100 * create_array((4, 1, 1, 1, 3), dims)
    shifts_comb_base = 10000 * create_array((5, 1, 2, 1, 3), dims)

    actual = registration_lib.combine_shifts(
        shifts_stain, shifts_comb, shifts_comb_base
    )

    expected = [
        [0, 10100, 20200],
        [60300, 70400, 80500],
        [120600, 130700, 140800],
        [180900, 191000, 201100],
        [24, 25, 26],
    ]
    expected = create_array((5, 1, 1, 1, 3), dims, expected)

    xr.testing.assert_identical(actual, expected)


@pytest.mark.smoke
@pytest.mark.gpu
def test_apply_shifts():
    shifts = [[0, 1, 0], [-1, 0, 0]]
    shifts = create_array(
        (2, 1, 1, 1, 3), ["channel", "z_chunk", "y_chunk", "x_chunk", "shift"], shifts
    )
    data = create_array((2, 2, 2, 2), ["channel", "z", "y", "x"])
    actual = registration_lib.apply_shifts(data, shifts, depth=(1, 1, 1), order=1)

    expected = [
        [[[0, 1], [0, 1]], [[4, 5], [4, 5]]],
        [[[12, 13], [14, 15]], [[12, 13], [14, 15]]],
    ]
    expected = create_array((2, 2, 2, 2), ["channel", "z", "y", "x"], expected)

    actual = actual.compute(scheduler="synchronous")
    xr.testing.assert_equal(actual, expected)


@pytest.mark.smoke
def test_align():
    data_in = create_array((2, 2, 2, 4), ["channel", "z", "y", "x"])
    data_in = data_in.chunk(2)

    shifts_in = [[[[[0, 1, 0]], [[99, 99, 99]]]], [[[[-1, 0, 0]], [[99, 99, 99]]]]]
    shifts_in = create_array(
        (2, 1, 2, 1, 3),
        ["channel", "z_chunk", "y_chunk", "x_chunk", "shift"],
        shifts_in,
    )

    data_out, shifts_out = registration_lib.align(data_in, shifts_in)

    data_expected = data_in[:, :, :, :2]
    shifts_expected = shifts_in[:, :, :1]

    xr.testing.assert_equal(data_out, data_expected)
    xr.testing.assert_equal(shifts_out, shifts_expected)


@pytest.mark.smoke
@pytest.mark.gpu
@pytest.mark.bigdata
@pytest.mark.parametrize("order", [1, 3])
def test_apply_shift_chunk(benchmark, testdata_big, order):
    data = tifffile.imread(testdata_big / "cells.tiff")
    shift = (2.2, -1.1, 3.2)

    data_in = np.expand_dims(data, 0)  # Give it a channel dimension of size 1
    shift_in = np.array(shift).reshape(
        (1, 1, 1, 1, 3)
    )  # Expected to have size=1 z/y/x dimensions.
    actual = benchmark(
        registration_lib.apply_shift_chunk, data_in, shift_in, order=order
    )

    actual = np.squeeze(actual)
    expected = ndimage.shift(data, shift, order=order)

    # Exclude testing the edges. The scipy and cupyimg.scipy ndimage interpolation schemes are
    # slighly different for the default mode='constant' at the edges.  There is work afoot
    # to do interpolation correctly across scipy and likely cupy.
    # https://github.com/scipy/scipy/issues/12773
    slices = tuple((slice(4, None), slice(-3), slice(5, None)))

    np.testing.assert_allclose(actual[slices], expected[slices], rtol=1e-7, atol=1e-7)


def create_array(shape, dims, arr=None):
    """Helper function to create xarray objects with certain shape/coordinates."""
    if arr is not None:
        arr = np.array(arr).reshape(shape)
    else:
        arr = np.arange(np.prod(shape)).reshape(shape)
    coords = [(d, range(s)) for d, s in zip(dims, shape)]
    return xr.DataArray(arr, coords)
