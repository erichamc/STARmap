"""Tests for registration.py"""
import pytest

import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr
from trackpy import artificial

from starmap import registration_dots


@pytest.fixture(name='vol')
def vol_fixture():
    """Test volume is of set of spheres, shifted slightly in each of 2 rounds x 2 channels."""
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

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=8).astype(np.uint16)
    data01 = ndimage.shift(data00, (2, 1, -1))
    data10 = ndimage.shift(data00, (1, 0, 1))
    data11 = ndimage.shift(data00, (0, -1, 1))

    # Stack into shape of (round, channel, z, y, x)
    data = np.stack([[data00, data01], [data10, data11]])

    coords = ['round', 'channel', 'z', 'y', 'x']
    coords = [(c, range(s)) for c, s in zip(coords, data.shape)]
    return xr.DataArray(da.from_array(data, chunks=(1, 1, 50, 25, 25)), coords=coords, name='counts')


@pytest.mark.smoke
def test_register(vol):
    """Test parallel registration for all base rounds and channels."""
    rounds = list(vol.coords['round'].values)
    channels = list(vol.coords['channel'].values)
    depth = (1, 3, 3)

    for rnd_base in rounds:
        for chn_base in channels:
            registered, _, _ = registration_dots.register(vol, rnd_base, chn_base, depth, None, 1)

            # NaN's appear near edges when shifts are applied from off the edge of the image.  For testing,
            # these are set to 0.
            actual = registered.fillna(0)

            # Broadcasting the expected data to all rounds/channels, as all rounds/channels should be
            # identical after shifts are found an corrected for (modulo NaNs which are filled with zero above).
            vol_expected = vol.data[rnd_base, chn_base]
            expected = np.broadcast_to(vol_expected, vol.data.shape)

            np.testing.assert_allclose(actual, expected, atol=1e-7, err_msg=f'error: rnd:{rnd_base} chn:{chn_base}')


@pytest.mark.smoke
def test_register_smooth(vol):
    """Test smoothing factor."""
    vol = vol.chunk({'x': 25, 'y': 25})
    rnd_base = 0
    chn_base = 0
    depth = (1, 3, 3)

    registration, _, _ = registration_dots.register(vol, rnd_base, chn_base, depth, 0, 1)

    # NaN's appear near edges when shifts are applied from off the edge of the image.  For testing,
    # these are set to 0.
    actual = registration.fillna(0)

    # Broadcasting the expected data to all rounds/channels, as all rounds/channels should be
    # identical after shifts are found an corrected for (modulo NaNs which are filled with zero above).
    vol_expected = vol.data[rnd_base, chn_base]
    expected = np.broadcast_to(vol_expected, vol.data.shape)

    np.testing.assert_allclose(actual, expected, atol=1e-7, err_msg=f'error: rnd:{rnd_base} chn:{chn_base}')


@pytest.mark.smoke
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
            shifts = registration_dots.calculate_shifts_chunk(vol, rnd_base, chn_base, upsample_factor=1)
            actual = shifts[:, :, 0, 0, 0, 2, :3]
            np.testing.assert_allclose(actual,
                                       expected[rnd_base][chn_base],
                                       atol=1e-7,
                                       err_msg=f'error: rnd:{rnd_base} chn:{chn_base}')
