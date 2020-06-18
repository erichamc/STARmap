"""Tests for normalization.py module."""

import dask.array as da
import numpy as np
import xarray as xr
from . import normalization


def test_normalize():
    data = np.zeros((1, 2, 8, 16, 16), np.int8)
    data[0, 0] = 10
    data[0, 1] = 2  # Expect this channel to be normalized to 10
    data = create_xarr(data, 4)

    actual = normalization.normalize(data, 0)

    expected = np.full((1, 2, 8, 16, 16), 10, np.int8)
    expected = create_xarr(expected, 8)
    xr.testing.assert_identical(actual, expected)


def create_xarr(arr, xy_chunk):
    data = xr.DataArray(da.from_array(arr, (1, -1, -1, xy_chunk, xy_chunk)),
                        dims=['round', 'channel', 'z', 'y', 'x'],
                        name='image')
    return data.stack(volume=('round', 'channel')).transpose('volume', ...)
