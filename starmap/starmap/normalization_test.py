"""Tests for normalization.py module."""

import dask.array as da
import numpy as np
import xarray as xr
import pytest

from starmap import normalization


@pytest.mark.smoke
def test_normalize_1():
    data = np.zeros((1, 2, 8), np.int8)
    data[0, 0] = 10
    data[0, 0, 4] = 20
    data[0, 1] = 4
    data[0, 1, 5] = 30
    data = create_xarr(data)

    actual = normalization.normalize(data, 0)

    expected = np.full((1, 2, 8), 10, np.int8)
    expected[0, 0, 4] = 20
    expected[0, 1, 5] = 20
    expected = create_xarr(expected)

    xr.testing.assert_identical(actual, expected)


@pytest.mark.smoke
def test_normalize_2():
    data = np.zeros((1, 2, 8), np.int8)
    data[0, 0] = 2
    data[0, 0, 1:3] = 5
    data[0, 1] = 42
    data[0, 1, 1:5] = 10
    data = create_xarr(data)

    actual = normalization.normalize(data, 1)

    expected = np.array([[
        [26, 42, 42, 26, 26, 26, 26, 26],
        [42, 10, 10, 10, 10, 42, 42, 42],
    ]])
    expected = create_xarr(expected)

    xr.testing.assert_identical(actual, expected)


def create_xarr(arr):
    return xr.DataArray(da.from_array(arr, (1, -1, 4)), dims=['round', 'channel', 'z'], name='image')
