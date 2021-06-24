import numpy as np
import dask.array as da
from dask.array.utils import assert_eq
import pytest

from starmap import utils


@pytest.mark.smoke
@pytest.mark.parametrize("use_dask", [False, True])
def test_proj_1d(use_dask):
    arr = np.array([0, 0, 5, 0, 2, 1])
    if use_dask:
        arr = da.asarray(arr)
    actual = utils.proj(arr, 0)
    assert_eq(actual, 5)


@pytest.mark.smoke
@pytest.mark.parametrize("use_dask", [False, True])
def test_proj_3d(use_dask):
    arr = np.array(
        [
            [[0, 1, 0, 3, 0], [0, 0, 5, 0, 0], [0, 0, 0, 0, 0]],
            [[0, 0, 2, 0, 0], [1, 1, 3, 0, 0], [2, 0, 0, 5, 2]],
            [[1, 0, 2, 0, 0], [1, 5, 3, 0, 0], [8, 2, 1, 1, 3]],
        ],
        dtype=np.uint16,
    )
    if use_dask:
        arr = da.asarray(arr)

    expected = np.array(
        [[1, 1, 2, 3, 0], [1, 1, 5, 0, 0], [2, 2, 1, 5, 2]], dtype=np.uint16
    )

    actual = utils.proj(arr, 0)
    np.testing.assert_equal(actual, expected)

    actual = utils.proj(arr, 0, keepdims=True)
    np.testing.assert_equal(actual, expected[None])
