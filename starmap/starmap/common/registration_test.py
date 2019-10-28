"""Tests for registration.py module."""
import numpy as np
from starmap.common import registration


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
