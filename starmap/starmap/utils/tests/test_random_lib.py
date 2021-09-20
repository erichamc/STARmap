"""Tests for random_utils.py module."""
import numpy as np
import pytest

from starmap.utils import random_lib


@pytest.mark.smoke
def test_info2seed():
    """Test a block_info that caused original algorithm to fail."""
    block_info = {
        0: {
            "shape": (1, 4, 63, 300, 300),
            "num-chunks": (1, 4, 1, 1, 1),
            "array-location": [(0, 1), (2, 3), (0, 63), (0, 300), (0, 300)],
            "chunk-location": (0, 2, 0, 0, 0),
        },
        None: {
            "shape": (1, 4, 1, 1, 1, 100000),
            "num-chunks": (1, 4, 1, 1, 1, 1),
            "array-location": [(0, 1), (2, 3), (0, 1), (0, 1), (0, 1), (0, 100000)],
            "chunk-location": (0, 2, 0, 0, 0, 0),
            "chunk-shape": (1, 1, 1, 1, 1, 100000),
            "dtype": np.dtype("uint16"),
        },
    }
    seed = random_lib.info2seed(block_info, "info2seedtest")
    np.testing.assert_equal(
        seed, np.array([1741115200, 3504016030, 966428049, 4202228647], dtype=np.uint32)
    )
