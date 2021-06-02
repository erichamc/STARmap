"""Tests for utils.py module."""
import numpy as np
import pytest
import xarray as xr

from starmap import utils


@pytest.mark.smoke
def test_max():
    shape = (2, 3, 5, 7, 11)
    data = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    arr = xr.DataArray(
        data,
        dims=["round", "channel", "z", "y", "x"],
        coords={"encoding": ("channel", ["a", "b", "c"])},
        attrs={"meaning": 42},
        name="testname",
    )
    actual = utils.max(arr, "z")

    data_expected = np.max(data, 2).reshape((2, 3, 1, 7, 11))
    expected = xr.DataArray(
        data_expected,
        dims=["round", "channel", "z", "y", "x"],
        coords={"encoding": ("channel", ["a", "b", "c"])},
        attrs={"meaning": 42},
        name="testname",
    )
    xr.testing.assert_identical(actual, expected)


@pytest.mark.smoke
@pytest.mark.parametrize(
    "chunks,min_chunk,expected_shape",
    [
        (((5, 5), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5,), (3,), (1,)), 1000, (5, 3, 1)),
        (((5, 5, 1), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5, 5), (5, 5, 1), (5, 5)), 2, (10, 10, 10)),
        (((5, 5), (5, 5), (5, 5, 1)), 2, (10, 10, 10)),
        (((5, 5), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5, 5, 1), (5, 5, 1), (5, 5, 1)), 2, (10, 10, 10)),
    ],
)
def test_trim_small_chunks(chunks, min_chunk, expected_shape):
    shape = utils.trim_small_chunks(chunks, min_chunk)
    assert shape == expected_shape
