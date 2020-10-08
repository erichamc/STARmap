"""Tests for registration_utils.py."""
import json
import os

import numpy as np
from scipy import ndimage
import xarray as xr
import pytest

from starmap import registration_utils

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.smoke
def test_nd_shift(random):  # pylint: disable=unused-argument
    """Test of custom image shift algorithm."""
    for _ in range(20):
        img = np.random.randint(0, 65536, size=(16, 16, 16), dtype=np.uint16)
        shift = np.random.randint(-10, 10, size=3, dtype=np.int)
        expected = ndimage.shift(img, shift, cval=3)
        actual = registration_utils.nd_shift(img, shift, cval=3)
        np.testing.assert_array_equal(actual, expected, err_msg='Error with shift %s' % str(shift))


@pytest.mark.smoke
def test_smooth_shifts():
    """Verify that spatial smooth of shifts works on a real shaped dataset."""
    # A file of random shifts with shape (round, channel, z_chunk, y_chunk, x_chunk, kind, shift) = (2, 3, 1, 4, 4, 3, 5)
    shifts_in = load_data_array('smooth_shifts_in.json')
    shifts_in.name = 'shifts'
    shifts_in.attrs = {'abc': 123}
    smoothing_chunks = {'round': 1, 'channel': 1, 'z_chunk': -1, 'y_chunk': -1, 'x_chunk': -1, 'kind': 1, 'shift': -1}
    shifts_smooth = registration_utils.smooth_shifts(shifts_in, smoothing_chunks, smooth_factor=0.2)
    shifts_smooth = shifts_smooth.compute(scheduler='single-threaded')

    shifts_expected = load_data_array('smooth_shifts_expected.json')
    shifts_expected.name = 'shifts_smooth'
    shifts_expected.attrs = {'abc': 123, 'smooth': 0.2}
    xr.testing.assert_allclose(shifts_smooth, shifts_expected)


def load_data_array(fname):
    fname = os.path.join(TESTDATA, fname)
    dct = json.load(open(fname))
    return xr.DataArray.from_dict(dct)
