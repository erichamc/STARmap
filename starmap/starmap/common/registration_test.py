"""Tests for registration.py module."""
import numpy as np
import pytest
from scipy import ndimage
from skimage import draw

from starmap.common import registration


def test_register_rounds():
    """Simple test to verify basic register_rounds functionality."""
    base_data = np.zeros((10, 10, 10))
    base_data[1:8, 1:8, 1:8] = draw.ellipsoid(2, 2, 2)

    data = ndimage.shift(base_data, (3, 1, -1))
    data = np.stack([data, data])  # 2 identical color channels

    reg_shift, error, diffphase, registered_data = registration.register_volume_to_dapi(base_data, data, 1)

    np.testing.assert_array_equal(reg_shift, (-3, -1, 1))
    assert error[0] == pytest.approx(0, abs=0.1)
    assert diffphase == pytest.approx(0, abs=1e-3)
    np.testing.assert_allclose(base_data, registered_data[0], atol=0.1)
    np.testing.assert_allclose(base_data, registered_data[1], atol=0.1)


def test_equalize():
    """Simple test to verify basic functionality."""
    data = np.array([
        [
            [1, 2, 3, 4],
            [10, 20, 30, 40],
            [10, 10, 20, 20],
        ],
        [
            [1, 2, 4, 8],
            [1, 1, 1, 1],
            [20, 20, 20, 20],
        ],
    ])
    expected = np.array([
        [
            [10, 20, 30, 40],
            [10, 20, 30, 40],
            [20, 20, 40, 40],
        ],
        [
            [1, 1, 1, 1],
            [1, 1, 1, 1],
            [1, 1, 1, 1],
        ],
    ])

    actual = registration.equalize(data, 1)
    assert (actual == expected).all()
