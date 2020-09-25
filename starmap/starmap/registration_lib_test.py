"""Tests for registration.py"""
import pytest

import numpy as np
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from . import registration_lib


@pytest.fixture(name='raw_img')
def raw_img_fixture():
    """Produce a small 3d volume with a blob in each octant and at the center."""
    shape = (50, 50, 50)
    pos = [
        (12, 12, 12),
        (12, 12, 37),
        (12, 37, 12),
        (12, 37, 37),
        (37, 12, 12),
        (37, 12, 37),
        (37, 37, 12),
        (37, 37, 37),
        (25, 25, 25),
    ]
    return artificial.draw_spots(shape, pos, size=3, bitdepth=8).astype(np.float)


@pytest.fixture(name='vol')
def vol_fixture(raw_img):
    """Test volume is of set of spheres, shifted slightly in each of 2 rounds x 2 channels."""
    data00 = raw_img  # stain0
    data01 = ndimage.shift(data00, (2, 1, -1))
    data02 = ndimage.shift(data00, (0, 1, 0))

    data10 = ndimage.shift(data00, (1, 0, 1))
    data11 = ndimage.shift(data00, (0, -1, 1))  # stain0
    data12 = ndimage.shift(data00, (1, 2, 1))

    data = np.stack([[data00, data01, data02], [data10, data11, data12]])
    coords = {
        'round': range(2),
        'channel': range(3),
        'encoding': (('round', 'channel'), [['stain0', 'stain1', 'stain4'], ['stain2', 'stain0', 'stain3']])
    }
    data = xr.DataArray(data, dims=['round', 'channel', 'z', 'y', 'x'], coords=coords)
    return data.chunk({'x': 25, 'y': 25})


def test_register(vol):
    round_base = 0
    stain_base = 'stain0'
    depth = (0, 3, 3)
    result, _, _ = registration_lib.register(vol, round_base, stain_base, depth)
    actual = result.fillna(0)

    data0 = vol.sel(round=0)
    data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
    expected = xr.concat([data0, data1], dim='round')

    xr.testing.assert_allclose(actual, expected, atol=1e-7)


def test_register_simple(vol):
    round_base = 0
    stain_base = 'stain0'
    depth = (0, 3, 3)
    result = registration_lib.register_simple(vol, round_base, stain_base, depth)
    actual = result.fillna(0).compute(schedule='synchronous')

    data0 = vol.sel(round=0)
    data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
    expected = xr.concat([data0, data1], dim='round')

    xr.testing.assert_allclose(actual, expected, atol=1e-7)


# TODO: Create test for stitching
# def test_register_smooth(vol):
#     round_base = 0
#     stain_base = 'stain0'
#     depth = (1, 3, 3)
#     result, _, _ = registration_lib.register(vol, round_base, stain_base, depth, smooth_factor=0)
#     actual = result.fillna(0)

#     data0 = vol.sel(round=0)
#     data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
#     expected = xr.concat([data0, data1], dim='round')
#     xr.testing.assert_allclose(actual, expected, atol=1e-7)
