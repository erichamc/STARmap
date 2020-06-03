"""Tests for registration.py"""
import os

import pytest

import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from . import registration_lib

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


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
    data00 = raw_img
    data01 = ndimage.shift(data00, (2, 1, -1))
    data0 = np.stack([data00, data01])
    data0 = create_xarray(data0, 0, ['stain0', 'stain1'])

    data10 = ndimage.shift(data00, (1, 0, 1))
    data11 = ndimage.shift(data00, (0, -1, 1))
    data12 = ndimage.shift(data00, (1, 2, 1))
    data1 = np.stack([data10, data11, data12])
    data1 = create_xarray(data1, 1, ['stain2', 'stain0', 'stain3'])

    return xr.concat([data0, data1], dim='volume').chunk((-1, 25, 25))


def test_register(vol):
    round_base = 0
    stain_base = 'stain0'
    depth_xy = 3
    depth_z = 1
    result, _, _ = registration_lib.register(vol, round_base, stain_base, depth_xy, depth_z)
    actual = result.fillna(0)

    data0 = vol.sel(round=0)
    data0 = expand_round(data0, 0)

    data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
    data1 = expand_round(data1, 1)

    expected = xr.concat([data0, data1], dim='volume')
    xr.testing.assert_allclose(actual, expected, atol=1e-7)


# TODO: Create test for stitching
# def test_register_smooth(vol):
#     round_base = 0
#     stain_base = 'stain0'
#     depth_xy = 3
#     depth_z = 1
#     result, _, _ = registration_lib.register(vol, round_base, stain_base, depth_xy, depth_z, smooth_factor=0)
#     actual = result.fillna(0)

#     data0 = vol.sel(round=0)
#     data0 = expand_round(data0, 0)

#     data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
#     data1 = expand_round(data1, 1)

#     expected = xr.concat([data0, data1], dim='volume')
#     xr.testing.assert_allclose(actual, expected, atol=1e-7)


def create_xarray(arr, rnd, stains):
    data = xr.DataArray(arr, dims=['channel', 'z', 'y', 'x'], coords={'encoding': ('channel', stains)})
    return expand_round(data, rnd)


def expand_round(data, rnd):
    data = data.expand_dims(round=[rnd])
    return data.stack(volume=('round', 'channel')).transpose('volume', ...)
