"""Tests for registration.py"""
import pathlib
import pytest

import numpy as np
from scipy import ndimage
import tifffile

from starmap import registration_lib

TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big'


@pytest.mark.smoke
@pytest.mark.bigdata
@pytest.mark.parametrize('upsample_factor,expected_shift', [
    (1, (-3, 22, -13)),
    (10, (-3.2, 22.4, -13.3)),
    (100, (-3.19, 22.42, -13.32)),
])
def test_calculate_shifts_chunk(benchmark, upsample_factor, expected_shift):
    chunk_base = tifffile.imread(TESTDATA_BIG / 'cells.tiff')
    chunk = tifffile.imread(TESTDATA_BIG / 'cells_shifted.tiff')  # shift = (3.19, -22.42, 13.32)

    actual = benchmark(registration_lib.calculate_shifts_chunk, chunk_base, chunk, upsample_factor)
    expected = np.array(expected_shift).reshape((1, 1, 1, 3))

    np.testing.assert_allclose(actual[..., :3], expected)  # shift
    np.testing.assert_allclose(actual[..., 3], 0.1, atol=0.1)  # error
    np.testing.assert_allclose(actual[..., 4], 0, atol=1e-3)  # diffphase


@pytest.mark.smoke
@pytest.mark.bigdata
@pytest.mark.parametrize('order', [1])
def test_apply_shift_chunk(benchmark, order):
    data = tifffile.imread(TESTDATA_BIG / 'cells.tiff')
    shift = (2.2, -1.1, 3.2)

    data_in = np.expand_dims(data, 0)  # Give it a channel dimension of size 1
    shift_in = np.array(shift).reshape((1, 1, 1, 1, 3))  # Expected to have size=1 z/y/x dimensions.
    actual = benchmark(registration_lib.apply_shift_chunk, data_in, shift_in, order=order)

    actual = np.squeeze(actual)
    expected = ndimage.shift(data, shift, order=order, mode='nearest')
    np.testing.assert_allclose(actual, expected, rtol=1e-7, atol=1e-7)
