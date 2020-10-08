"""Tests for utils.py module."""
import pytest

import dask.array as da
import xarray as xr

from starmap import utils


@pytest.mark.smoke
def test_da_rechunk_for_depth():
    """Validate consolidation in dask of final 2 chunks when depth is large."""
    arr = da.zeros((9, 10, 12), chunks=4)
    actual = utils.da_rechunk_for_depth(arr, {0: 2, 1: 3, 2: 0})
    assert actual.chunks == ((4, 3, 2), (4, 3, 3), (4, 4, 4))


@pytest.mark.smoke
def test_rechunk_for_depth():
    """Validate consolidation in xarray of final 2 chunks when depth is large."""
    arr = xr.DataArray(da.zeros((9, 10, 12), chunks=4), dims=('z', 'y', 'x'))
    actual = utils.rechunk_for_depth(arr, {'z': 2, 'y': 3, 'x': 0})
    assert actual.chunks == ((4, 3, 2), (4, 3, 3), (4, 4, 4))
