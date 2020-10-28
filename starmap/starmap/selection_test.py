"""Tests for selection.py."""
import pytest

import xarray as xr

from starmap import selection


@pytest.mark.smoke
def test_sel_coord():
    data = xr.DataArray([10, 20, 30, 40], dims=['x'], coords={'x': [0, 1, 2, 3], 'e': ('x', ['A', 'B', 'C', 'D'])})
    actual = selection.sel_coord(data, 'e', 'B')
    expected = xr.DataArray([20], dims=['x'], coords={'x': [1], 'e': ('x', ['B'])})
    xr.testing.assert_equal(actual, expected)


@pytest.mark.smoke
def test_sel_coord_multiple_matches():
    data = xr.DataArray([10, 20, 30, 40], dims=['x'], coords={'x': [0, 1, 2, 3], 'e': ('x', ['A', 'B', 'B', 'B'])})
    actual = selection.sel_coord(data, 'e', 'B')
    expected = xr.DataArray([20, 30, 40], dims=['x'], coords={'x': [1, 2, 3], 'e': ('x', ['B', 'B', 'B'])})
    xr.testing.assert_equal(actual, expected)


@pytest.mark.smoke
def test_sel_coord_multidim():
    data = xr.DataArray([[10, 20, 30, 40], [50, 60, 70, 80]],
                        dims=['y', 'x'],
                        coords={
                            'y': [100, 101],
                            'x': [0, 1, 2, 3],
                            'e': (('y', 'x'), [['A', 'B', 'B', 'B'], ['C', 'B', 'B', 'B']])
                        })
    actual = selection.sel_coord(data, 'e', 'B')
    expected = xr.DataArray([[20, 30, 40], [60, 70, 80]],
                            dims=['y', 'x'],
                            coords={
                                'y': [100, 101],
                                'x': [1, 2, 3],
                                'e': (('y', 'x'), [['B', 'B', 'B'], ['B', 'B', 'B']])
                            })
    xr.testing.assert_equal(actual, expected)


@pytest.mark.smoke
def test_sel_coord_multidim_not_full_rank():
    data = xr.DataArray([[10, 20, 30, 40], [50, 60, 70, 80]],
                        dims=['y', 'x'],
                        coords={
                            'y': [100, 101],
                            'x': [0, 1, 2, 3],
                            'e': (('y', 'x'), [['A', 'B', 'B', 'Q'], ['C', 'B', 'B', 'B']])
                        })
    actual = selection.sel_coord(data, 'e', 'B')

    # Still returns all 6 elements, even though only 5 were selected.
    expected = xr.DataArray([[20, 30, 40], [60, 70, 80]],
                            dims=['y', 'x'],
                            coords={
                                'y': [100, 101],
                                'x': [1, 2, 3],
                                'e': (('y', 'x'), [['B', 'B', 'Q'], ['B', 'B', 'B']])
                            })
    xr.testing.assert_equal(actual, expected)
