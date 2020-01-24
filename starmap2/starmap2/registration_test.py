"""Tests for registration.py"""

import dask.array as da
import numpy as np
from scipy import ndimage
from skimage import draw

from . import registration


def test_myshift():
    for _ in range(20):
        img = np.random.randint(0, 65536, size=(16, 16, 16), dtype=np.uint16)
        shift = np.random.randint(-10, 10, size=3, dtype=np.int)
        expected = ndimage.shift(img, shift)
        actual = registration.myshift(img, shift)
        np.testing.assert_array_equal(actual, expected, err_msg='Error with shift %s' % str(shift))


def test_run():
    """Test to verify parallelization is working."""
    data = da.zeros((2, 4, 8, 1024, 1024), chunks=(-1, -1, -1, 256, 256))
    expected = registration.register(data, xy_depth=20, rnd_base=0, chn_base=1, upsample_factor=2)
    assert expected.shape == data.shape


def test_register_rounds():
    """Simple test to verify basic functionality."""

    # Base image is a sphere
    img = np.zeros((10, 10, 10))
    img[1:8, 1:8, 1:8] = draw.ellipsoid(2, 2, 2)

    # Each round/channel is offset by some amount.  The variable dataRC is the data for round R and channel C.
    data00 = img
    data01 = ndimage.shift(img, (2, 1, -1))
    data10 = ndimage.shift(img, (1, 0, 1))
    data11 = ndimage.shift(img, (0, -1, 1))

    # Stack into shape of (channel, round, z, y, x)
    data0 = np.stack([data00, data01])
    data1 = np.stack([data10, data11])
    data = np.stack([data0, data1])

    # Verify registration to each of the round/channel combinations
    for rnd_base in range(data.shape[0]):
        for chn_base in range(data.shape[1]):
            actual = registration.register_chunk(data, rnd_base=rnd_base, chn_base=chn_base, upsample_factor=2)
            print(actual)
            asdf
            assert actual.shape == data.shape

            # Expect all images to be aligned to base.
            expected = data[rnd_base, chn_base]
            for rnd_check in range(data.shape[0]):
                for chn_check in range(data.shape[1]):
                    np.testing.assert_allclose(
                        expected,
                        actual[rnd_check, chn_check],
                        atol=0.1,
                        err_msg=f'registering to {rnd_base}, {chn_base} and checking {rnd_check}, {chn_check}')
