"""Tests for registration.py"""
import pytest

import dask.array as da
import numpy as np
from scipy import ndimage
from skimage import draw
import xarray as xr

from . import registration

NA = np.nan


def test_nd_shift(random):  # pylint: disable=unused-argument
    """Test of custom image shift algorithm."""
    for _ in range(20):
        img = np.random.randint(0, 65536, size=(16, 16, 16), dtype=np.uint16)
        shift = np.random.randint(-10, 10, size=3, dtype=np.int)
        expected = ndimage.shift(img, shift, cval=3)
        actual = registration.nd_shift(img, shift, cval=3)
        np.testing.assert_array_equal(actual, expected, err_msg='Error with shift %s' % str(shift))


@pytest.fixture(name='vol')
def vol_fixture():
    """Test volume is a sphere in a 16^3 pixel volume, shifted slightly across 2 rounds x 2 channels."""
    # Base image is a sphere
    img = np.zeros((16, 16, 16))
    img[4:11, 4:11, 4:11] = draw.ellipsoid(2, 2, 2)

    # Each round/channel is offset by some amount.  The variable dataRC is the data for round R and channel C.
    data00 = img.copy()
    data01 = ndimage.shift(img, (2, 1, -1))
    data10 = ndimage.shift(img, (1, 0, 1))
    data11 = ndimage.shift(img, (0, -1, 1))

    # Stack into shape of (round, channel, z, y, x)
    return np.stack([[data00, data01], [data10, data11]])


@pytest.fixture(name='vol_xr')
def vol_xr_fixture(vol):
    coords = ['round', 'channel', 'z', 'y', 'x']
    coords = [(c, range(s)) for c, s in zip(coords, vol.shape)]
    return xr.DataArray(da.from_array(vol, chunks=(1, 1, -1, 4, 4)), coords=coords, name='counts')


def test_register_full(vol_xr):
    """Test parallel registration for all base rounds and channels."""
    for rnd_base in vol_xr.coords['round'].values:
        for chn_base in vol_xr.coords['channel'].values:
            actual = registration.register_full(vol_xr, rnd_base=rnd_base, chn_base=chn_base, xy_depth=3)
            actual = np.nan_to_num(actual)

            # Expected all rounds/channels to be shifted to be the same as this base round and channel.
            vol_expected = vol_xr.data[rnd_base, chn_base]
            expected = np.broadcast_to(vol_expected, vol_xr.data.shape)

            np.testing.assert_allclose(actual, expected, atol=1e-7, err_msg='error: rnd:{rnd_base} chn:{chn_base}')


def test_shifts_chunk(vol):
    """Test single chunk registration for all base rounds and channels."""
    expected = [
        [
            [[[NA, NA, NA], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: round 0, channel 0
            [[[2, 1, -1], [NA, NA, NA]], [[1, 1, -2], [2, 2, -2]]]  # base: round 0, channel 1
        ],
        [
            [[[1, 0, 1], [-1, -1, 2]], [[NA, NA, NA], [1, 1, 0]]],  # base: round 1, channel 0
            [[[0, -1, 1], [-2, -2, 2]], [[-1, -1, 0], [NA, NA, NA]]]  # base: round 1, channel 1
        ]
    ]

    for rnd_base in range(vol.shape[0]):
        for chn_base in range(vol.shape[1]):
            result = registration.shifts_chunk(vol, rnd_base=rnd_base, chn_base=chn_base, upsample_factor=1)
            actual = result[:, :, 10:13]  # Result contains intermediate data.  Just test the final 3-d shift
            np.testing.assert_allclose(actual, expected[rnd_base][chn_base], atol=1e-7)
