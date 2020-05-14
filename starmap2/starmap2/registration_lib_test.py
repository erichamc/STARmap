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


@pytest.fixture(name='base')
def base_fixture(raw_img):
    data = ndimage.shift(raw_img, (-1, 2, 0))
    coords = ['z', 'y', 'x']
    coords = [(c, range(s)) for c, s in zip(coords, data.shape)]
    return xr.DataArray(da.from_array(data, chunks=(50, 25, 25)), coords=coords, name='counts')


@pytest.fixture(name='vol')
def vol_fixture(raw_img):
    """Test volume is of set of spheres, shifted slightly in each of 2 rounds x 2 channels."""
    data00 = raw_img
    data01 = ndimage.shift(data00, (2, 1, -1))
    data10 = ndimage.shift(data00, (1, 0, 1))
    data11 = ndimage.shift(data00, (0, -1, 1))

    # Stack into shape of (round, channel, z, y, x)
    data = np.stack([[data00, data01], [data10, data11]])

    coords = ['round', 'channel', 'z', 'y', 'x']
    coords = [(c, range(s)) for c, s in zip(coords, data.shape)]
    return xr.DataArray(da.from_array(data, chunks=(1, 1, 50, 25, 25)), coords=coords, name='counts')


def test_register(base, vol):
    channels = {0: 1, 1: 0}
    depth_xy = 3
    depth_z = 1
    result = registration_lib.register(base, vol, channels, depth_xy, depth_z)
    actual = result['registered'].fillna(0)

    # Expected that all 4 channels are shifted by the amount that aligns the shift in the base image
    # to the channel used to align each round.
    # (-3,  1,  1) = (-1,  2,  0) - ( 2,  1, -1)
    # (-2,  2, -1) = (-1,  2,  0) - ( 0, -1,  1)
    expected = np.stack([ndimage.shift(vol[0], (0, -3, 1, 1)), ndimage.shift(vol[1], (0, -2, 2, -1))])
    np.testing.assert_allclose(actual, expected, atol=1e-7)
