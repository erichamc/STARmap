"""Tests for registration.py"""
import dask
import dask.array as da
import numpy as np
import pytest
import xarray as xr
from scipy import ndimage
from trackpy import artificial

from starmap.registration import registration_dots


@pytest.fixture(name="vol")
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

    coords = [
        ("round", [1, 3]),
        ("channel", [0, 3]),
        ("z", range(50)),
        ("y", range(50)),
        ("x", range(50)),
    ]
    return xr.DataArray(
        da.from_array(data, chunks=(1, 1, 50, 25, 25)), coords=coords, name="counts"
    )


@pytest.mark.smoke
def test_calculate_shifts(vol):
    """Test chunked registration for all base rounds and channels."""
    expected = [
        [[[0, 0, 0], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: channel 0
        [[[2, 1, -1], [0, 0, 0]], [[1, 1, -2], [2, 2, -2]]],  # base: channel 1
    ]

    dims = ["round", "channel", "z_chunk", "y_chunk", "x_chunk", "shift"]
    coords = {
        "round": [1, 3],
        "channel": [0, 3],
        "z_chunk": [0],
        "y_chunk": [0, 1],
        "x_chunk": [0, 1],
        "shift_kind": 2,
        "shift": range(3),
    }

    for chn_idx, chn_base in enumerate(vol["channel"]):
        actual = registration_dots.calculate_dot_shifts(
            vol, chn_base, upsample_factor=1
        )
        actual = actual[
            :, :, :, :, :, 2, :3
        ]  # Test only total shift (shift_kind=2) and zyx coords (shift=[0,1,2])

        expected_chn = np.array(expected[chn_idx], np.float32)
        # All y and x chunks have same shift
        # TODO: create tests with different shifts per chunk
        expected_chn = np.stack([expected_chn, expected_chn], axis=2)  # x_chunk
        expected_chn = np.stack([expected_chn, expected_chn], axis=2)  # y_chunk
        expected_chn = np.expand_dims(expected_chn, axis=2)  # z_chunk

        expected_chn = xr.DataArray(expected_chn, dims=dims, coords=coords)
        with dask.config.set(scheduler="synchronous"):
            xr.testing.assert_allclose(actual, expected_chn)


@pytest.mark.smoke
def test_calculate_shifts_chunk(vol):
    """Test single chunk registration for all base rounds and channels."""
    expected = [
        [[[0, 0, 0], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: channel 0
        [[[2, 1, -1], [0, 0, 0]], [[1, 1, -2], [2, 2, -2]]],  # base: channel 1
    ]

    for chn_idx in range(vol.shape[1]):
        shifts = registration_dots.calculate_dot_shifts_chunk(
            vol, chn_idx, upsample_factor=1, order=3
        )
        actual = shifts[
            ..., 2, :3
        ]  # Test only total shift (shift_kind=2) and zyx coords (shift=[0,1,2])
        expected_chn = np.array(expected[chn_idx], np.float32)
        expected_chn = expected_chn.reshape((2, 2, 1, 1, 1, 3))
        np.testing.assert_allclose(
            actual, expected_chn, atol=1e-7, err_msg=f"error: chn_idx:{chn_idx}"
        )
