"""Tests for registration_utils.py."""

import numpy as np
from scipy import ndimage

from . import registration_utils


def test_nd_shift(random):  # pylint: disable=unused-argument
    """Test of custom image shift algorithm."""
    for _ in range(20):
        img = np.random.randint(0, 65536, size=(16, 16, 16), dtype=np.uint16)
        shift = np.random.randint(-10, 10, size=3, dtype=np.int)
        expected = ndimage.shift(img, shift, cval=3)
        actual = registration_utils.nd_shift(img, shift, cval=3)
        np.testing.assert_array_equal(actual, expected, err_msg='Error with shift %s' % str(shift))
