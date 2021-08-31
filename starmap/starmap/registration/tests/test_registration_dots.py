"""Tests for registration.py"""
import dask
import dask.array as da
import numpy as np
import pytest
from dask.array.utils import assert_eq
from scipy import ndimage
from trackpy import artificial

from starmap.registration import registration_dots


@pytest.fixture
def dask_sync():
    with dask.config.set(scheduler="synchronous"):
        yield


@pytest.fixture
def vol():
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
    return da.from_array(data, chunks=(1, 1, 50, 25, 25))


@pytest.mark.smoke
@pytest.mark.gpu
def test_calculate_shifts(vol):
    """Test chunked registration for all base rounds and channels."""
    expected = np.array(
        [
            [[[0, 0, 0], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: channel 0
            [[[2, 1, -1], [0, 0, 0]], [[1, 1, -2], [2, 2, -2]]],  # base: channel 1
        ],
        dtype=np.float64,
    )

    for chn_idx in range(vol.shape[1]):
        actual = registration_dots.calculate_dot_shifts(vol, chn_idx)

        # Expand out and broadcast the z_chunk, y_chunk, and x_chunk
        # TODO: create tests with different shifts per chunk
        expected_chn = np.expand_dims(expected[chn_idx], (2, 3, 4))
        expected_chn = np.broadcast_to(expected_chn, (2, 2, 1, 2, 2, 3))

        assert_eq(actual, expected_chn, err_msg=f"chn_idx:{chn_idx}")


@pytest.mark.smoke
@pytest.mark.gpu
def test_calculate_shifts_chunk(vol):
    """Test single chunk registration for all base rounds and channels."""
    expected = np.array(
        [
            [[[0, 0, 0], [-2, -1, 1]], [[-1, 0, -1], [0, 1, -1]]],  # base: channel 0
            [[[2, 1, -1], [0, 0, 0]], [[1, 1, -2], [2, 2, -2]]],  # base: channel 1
        ],
        dtype=np.float64,
    )

    for chn_idx in range(vol.shape[1]):
        shifts = registration_dots.calculate_dot_shifts_chunk(vol, chn_idx)
        expected_chn = np.array(expected[chn_idx])
        expected_chn = expected_chn.reshape((2, 2, 1, 1, 1, 3))
        assert_eq(shifts, expected_chn, err_msg=f"chn_idx:{chn_idx}")
