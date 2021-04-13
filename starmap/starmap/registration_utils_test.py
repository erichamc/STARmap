"""Tests for registration_utils.py."""
import json
import os

import pytest
import xarray as xr

from starmap import registration_utils

TESTDATA = os.path.join(os.path.dirname(__file__), "testdata")


@pytest.mark.smoke
def test_smooth_shifts():
    """Verify that spatial smooth of shifts works on a real shaped dataset."""
    # A file of random shifts with shape:
    # (round, channel, z_chunk, y_chunk, x_chunk, shift_kind, shift) = (2, 3, 1, 4, 4, 3, 5)
    shifts_in = load_data_array("smooth_shifts_in.json")
    shifts_in.name = "shifts"
    shifts_in.attrs = {"abc": 123}
    smoothing_chunks = {
        "round": 1,
        "channel": 1,
        "z_chunk": -1,
        "y_chunk": -1,
        "x_chunk": -1,
        "shift_kind": 1,
        "shift": -1,
    }
    shifts_smooth = registration_utils.smooth_shifts(
        shifts_in, smoothing_chunks, smooth_factor=0.2
    )
    shifts_smooth = shifts_smooth.compute(scheduler="single-threaded")

    shifts_expected = load_data_array("smooth_shifts_expected.json")
    shifts_expected.name = "shifts_smooth"
    shifts_expected.attrs = {"abc": 123, "smooth": 0.2}
    xr.testing.assert_allclose(shifts_smooth, shifts_expected)


def load_data_array(fname):
    fname = os.path.join(TESTDATA, fname)
    dct = json.load(open(fname))
    return xr.DataArray.from_dict(dct)
