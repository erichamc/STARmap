"""Tests for registration.py"""
import pathlib

import numpy as np
import pytest
import tifffile
from scipy import ndimage

from starmap import registration_lib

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
