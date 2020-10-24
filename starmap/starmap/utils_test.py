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


@pytest.mark.smoke
def test_da_rechunk_for_depth():
    """Validate consolidation in dask of final 2 chunks when depth is large."""
    arr = da.zeros((9, 10, 12), chunks=4)
    actual = utils.da_rechunk_for_depth(arr, {0: 2, 1: 3, 2: 0})
    assert actual.chunks == ((4, 3, 2), (4, 3, 3), (4, 4, 4))


@pytest.mark.smoke
def test_xr_rechunk_for_depth():
    """Validate consolidation in xarray of final 2 chunks when depth is large."""
    arr = xr.DataArray(da.zeros((9, 10, 12), chunks=4), dims=('z', 'y', 'x'))
    actual = utils.rechunk_for_depth(arr, {'z': 2, 'y': 3, 'x': 0})
    assert actual.chunks == ((4, 3, 2), (4, 3, 3), (4, 4, 4))


TEST_CASES = [
    ((4, 4, 4), 0, (4, 4, 4)),
    ((4, 4, 2), 3, (4, 3, 3)),
    ((4, 4, 1), 2, (4, 3, 2)),
    ((5, 2, 2), 3, (3, 3, 3)),
]


@pytest.mark.smoke
@pytest.mark.parametrize('chunks_in, depth, chunks_out', TEST_CASES)
def test_rechunk_for_depth(chunks_in, depth, chunks_out):
    assert utils._rechunk_for_depth(chunks_in, depth) == chunks_out


@pytest.mark.smoke
def test_rechunk_for_depth_no_go():
    with pytest.raises(ValueError):
        utils._rechunk_for_depth((4, 2, 2), 3)
