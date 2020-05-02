"""Tests for registration.py"""
import json
import os

import pytest

import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from . import registration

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
    data = raw_img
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


def test_register_dapi(base, vol):
    vol = vol.sel(round=0)  # We only work with single rounds of data
    channel = 1
    depth_xy = 3
    depth_z = 1
    result = registration.register_dapi(base, vol, channel, depth_xy, depth_z=depth_z)
    actual = result['registered'].fillna(0)

    # Expected that all 4 channels are shifted by the amount that lines channel 1 with the
    # base image (base image is equal to channel 0, so this is negative the data01 shift in
    # vol_fixture)
    expected = ndimage.shift(vol, (0, -2, -1, 1))
    np.testing.assert_allclose(actual, expected, atol=1e-7)


def test_register_dots(vol):
    """Test parallel registration for all base rounds and channels."""
    rounds = list(vol.coords['round'].values)
    channels = list(vol.coords['channel'].values)
    depth_xy = 3
    depth_z = 1

    for rnd_base in rounds:
        for chn_base in channels:
            result = registration.register_dots(vol, rnd_base, chn_base, depth_xy, depth_z=depth_z)

            # NaN's appear near edges when shifts are applied from off the edge of the image.  For testing,
            # these are set to 0.
            actual = result['registered'].fillna(0)

            # Broadcasting the expected data to all rounds/channels, as all rounds/channels should be
            # identical after shifts are found an corrected for (modulo NaNs which are filled with zero above).
            vol_expected = vol.data[rnd_base, chn_base]
            expected = np.broadcast_to(vol_expected, vol.data.shape)

            np.testing.assert_allclose(actual, expected, atol=1e-7, err_msg=f'error: rnd:{rnd_base} chn:{chn_base}')


def test_calculate_shifts_chunk(vol):
    """Test single chunk registration for all base rounds and channels."""
    expected = [
        [
            [[[0, 0, 0], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: round 0, channel 0
            [[[2, 1, -1], [0, 0, 0]], [[1, 1, -2], [2, 2, -2]]]  # base: round 0, channel 1
        ],
        [
            [[[1, 0, 1], [-1, -1, 2]], [[0, 0, 0], [1, 1, 0]]],  # base: round 1, channel 0
            [[[0, -1, 1], [-2, -2, 2]], [[-1, -1, 0], [0, 0, 0]]]  # base: round 1, channel 1
        ]
    ]

    for rnd_base in range(vol.shape[0]):
        for chn_base in range(vol.shape[1]):
            result = registration.calculate_shifts_chunk(vol, rnd_base, chn_base, upsample_factor=1)
            actual = result[:, :, 0, 0, 0, 2, :3]
            np.testing.assert_allclose(actual,
                                       expected[rnd_base][chn_base],
                                       atol=1e-7,
                                       err_msg=f'error: rnd:{rnd_base} chn:{chn_base}')


def test_smooth_shifts():
    """Verify that spatial smooth of shifts works on a real shaped dataset."""
    # A file of random shifts with shape (round, channel, z_chunk, y_chunk, x_chunk, kind, shift) = (2, 3, 1, 4, 4, 3, 5)
    shifts_in = load_data_array('smooth_shifts_in.json')
    shifts_smooth = registration.smooth_shifts(shifts_in, smooth=0.2)
    shifts_smooth = shifts_smooth.compute(scheduler='single-threaded')
    shifts_expected = load_data_array('smooth_shifts_expected.json')
    xr.testing.assert_equal(shifts_smooth, shifts_expected)


def load_data_array(fname):
    fname = os.path.join(TESTDATA, fname)
    dct = json.load(open(fname))
    return xr.DataArray.from_dict(dct)


def test_nd_shift(random):  # pylint: disable=unused-argument
    """Test of custom image shift algorithm."""
    for _ in range(20):
        img = np.random.randint(0, 65536, size=(16, 16, 16), dtype=np.uint16)
        shift = np.random.randint(-10, 10, size=3, dtype=np.int)
        expected = ndimage.shift(img, shift, cval=3)
        actual = registration.nd_shift(img, shift, cval=3)
        np.testing.assert_array_equal(actual, expected, err_msg='Error with shift %s' % str(shift))
