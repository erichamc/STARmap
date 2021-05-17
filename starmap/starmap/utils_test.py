"""Tests for utils.py module."""
import dask.array as da
import numpy as np
import pytest
import xarray as xr
from dask.array.utils import assert_eq

from starmap import utils


@pytest.mark.smoke
def test_max_z():
    shape = (2, 3, 5, 7, 11)
    data = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    arr = xr.DataArray(
        data,
        dims=["round", "channel", "z", "y", "x"],
        coords={"encoding": ("channel", ["a", "b", "c"])},
        attrs={"meaning": 42},
        name="testname",
    )
    actual = utils.max_z(arr)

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
    "in_shape,res,chunks,min_chunk,expected_shape",
    [
        ((10, 10, 10), (1000, 1000, 1000), 5, 2, (10, 10, 10)),
        ((5, 3, 1), (1000, 1000, 1000), 5, 1000, (5, 3, 1)),
        ((11, 10, 10), (1000, 1000, 1000), 5, 2, (10, 10, 10)),
        ((10, 11, 10), (1000, 1000, 1000), 5, 2, (10, 10, 10)),
        ((10, 10, 11), (1000, 1000, 1000), 5, 2, (10, 10, 10)),
        ((10, 10, 10), (100, 100, 100), 5, 0.2, (10, 10, 10)),
        ((11, 11, 11), (100, 100, 100), 5, 0.2, (10, 10, 10)),
    ],
)
def test_trim_small_chunks(in_shape, res, chunks, min_chunk, expected_shape):
    orig = da.zeros((1, 1) + in_shape, chunks=chunks)
    result = utils.trim_small_chunks(orig, res, min_chunk)
    assert result.shape[2:] == expected_shape


@pytest.mark.smoke
def test_map_overlap_wait():
    """Copy of test_map_overlap to make sure all functionality is still present."""
    x = da.arange(10, chunks=5)
    y = utils.map_overlap_wait(lambda x: x + len(x), x, depth=2, dtype=x.dtype)
    assert_eq(y, np.arange(10) + 5 + 2 + 2)

    x = da.arange(10, chunks=5)
    y = utils.map_overlap_wait(
        lambda x: x + len(x), x, depth=np.int64(2), dtype=x.dtype
    )
    assert all([(type(s) is int) for s in y.shape])
    assert_eq(y, np.arange(10) + 5 + 2 + 2)

    x = da.ones((10, 10), chunks=(3, 4))
    z = utils.map_overlap_wait(lambda x: x, x, depth={1: 5})
    assert z.chunks[0] == x.chunks[0]  # don't rechunk the first dimension

    x = np.arange(16).reshape((4, 4))
    d = da.from_array(x, chunks=(2, 2))
    exp1 = utils.map_overlap_wait(lambda x: x + x.size, d, depth=1, dtype=d.dtype)
    exp2 = utils.map_overlap_wait(
        lambda x: x + x.size,
        d,
        depth={0: 1, 1: 1},
        boundary={0: "reflect", 1: "none"},
        dtype=d.dtype,
    )
    exp3 = utils.map_overlap_wait(
        lambda x: x + x.size, d, depth={1: 1}, boundary={1: "reflect"}, dtype=d.dtype
    )
    exp4 = utils.map_overlap_wait(
        lambda x: x + x.size,
        d,
        depth={1: (1, 0)},
        boundary={0: "none", 1: "none"},
        dtype=d.dtype,
    )
    assert_eq(exp1, x + 16)
    assert_eq(exp2, x + 12)
    assert_eq(exp3, x + 8)
    assert_eq(
        exp4,
        np.block(
            [[x[0:2, 0:2] + 4, x[0:2, 2:4] + 6], [x[2:4, 0:2] + 4, x[2:4, 2:4] + 6]]
        ),
    )
