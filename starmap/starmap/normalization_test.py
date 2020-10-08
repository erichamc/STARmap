"""Tests for normalization.py module."""

import dask.array as da
import numpy as np
import xarray as xr
import pytest

from starmap import normalization


@pytest.mark.smoke
def test_normalize():
    data = np.zeros((2, 2, 8, 16, 16), np.int8)
    data[0, 0] = 10
    data[0, 1] = 4
    data[1, 0] = 2
    data[1, 1] = 42
    data = create_xarr(data, 4)

    actual = normalization.normalize(data, 1)

    expected_0 = np.full((2, 8, 16, 16), 4, np.int8)
    expected_1 = np.full((2, 8, 16, 16), 42, np.int8)
    expected = create_xarr(np.stack([expected_0, expected_1]), 8)

    xr.testing.assert_identical(actual, expected)


def create_xarr(arr, xy_chunk):
    return xr.DataArray(da.from_array(arr, (1, -1, -1, xy_chunk, xy_chunk)),
                        dims=['round', 'channel', 'z', 'y', 'x'],
                        name='image')
