"""Tests for utils.py module."""
import pytest

import dask.array as da
import numpy as np
import xarray as xr

from starmap import utils


@pytest.mark.smoke
def test_max_z():
    shape = (2, 3, 5, 7, 11)
    data = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    arr = xr.DataArray(data,
                       dims=['round', 'channel', 'z', 'y', 'x'],
                       coords={'encoding': ('channel', ['a', 'b', 'c'])},
                       attrs={'meaning': 42},
                       name='testname')
    actual = utils.max_z(arr)

    data_expected = np.max(data, 2).reshape((2, 3, 1, 7, 11))
    expected = xr.DataArray(data_expected,
                            dims=['round', 'channel', 'z', 'y', 'x'],
                            coords={'encoding': ('channel', ['a', 'b', 'c'])},
                            attrs={'meaning': 42},
                            name='testname')
    xr.testing.assert_identical(actual, expected)
