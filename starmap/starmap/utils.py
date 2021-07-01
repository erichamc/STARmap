"""Common utility functions."""
import logging

import dask
import dask.array as da
import numpy as np
import prometheus_client as prom
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)
from concurrent.futures import CancelledError

logger = logging.getLogger(__name__)


STATE_ENUM = prom.Enum(
    "starmap_state",
    "State of the pipeline processing",
    ["table"],
    states=["running", "stopped"],
)


def update_state(func):
    def wrapper_func(*args, **kwargs):
        self = args[0]
        table_name = self.__class__.__name__
        STATE_ENUM.labels(table=table_name).state("running")
        retval = func(*args, **kwargs)
        STATE_ENUM.labels(table=table_name).state("stopped")
        return retval

    return wrapper_func


@retry(
    retry=(retry_if_exception_type(CancelledError) | retry_if_exception_type(OSError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def compute(*args, **kwargs):
    """Run dask.compute with retries for CancelledErrors."""
    return dask.compute(*args, **kwargs)


def df_filter(df, rounds, channels, suffix=""):
    rounds = list(set(rounds))
    channels = list(set(channels))
    return df[df["round" + suffix].isin(rounds) & df["channel" + suffix].isin(channels)]


def trim_small_chunks(chunks, min_chunk):
    """Trim small edge chunks from a dataset.

    Parameters
    ----------
    chunks: tuple of tuples
        Dask chunk sizes.  Length is number of dimensions.
    min_chunk: int
        Minimum edge chunk size.  Edge chunks smaller than this are removed,
        unless they are the only chunk in given dimension.
    Returns
    -------
    shape: tuple with same length as `chunks`
        Original data with edge chunks possibly removed.
    """
    if not da.core._check_regular_chunks(chunks):
        raise ValueError("Cannot trim chunks with irregular chunking: %s" % chunks)

    return tuple(get_limit(c, min_chunk) for c in chunks)


def get_limit(chunks, min_chunk):
    if len(chunks) > 1:
        if chunks[-1] < min_chunk:
            return np.sum(chunks[:-1])
    return np.sum(chunks)


# Adapted from dask.array.map_overlap and dask.array.blockwise
def blockwise_overlap(
    func, out_ind, arr, arr_ind, aux, aux_ind, depth, boundary=None, trim=True, **kwargs
):
    """Variation on map_overlap using blockwise that maps data and aux data, with overlaps in the data."""
    depth2 = da.overlap.coerce_depth(arr.ndim, depth)
    boundary2 = da.overlap.coerce_boundary(arr.ndim, boundary)

    for i in range(arr.ndim):
        if isinstance(depth2[i], tuple) and boundary2[i] != "none":
            raise NotImplementedError(
                "Asymmetric overlap is currently only implemented "
                "for boundary='none', however boundary for dimension "
                "{} is {}".format(i, boundary2[i])
            )

    assert all(type(c) is int for cc in arr.chunks for c in cc)
    arr_overlap = da.overlap.overlap(arr, depth=depth2, boundary=boundary2)
    assert all(type(c) is int for cc in arr_overlap.chunks for c in cc)

    arr_result = da.blockwise(
        func, out_ind, arr_overlap, arr_ind, aux, aux_ind, **kwargs
    )

    assert all(type(c) is int for cc in arr_result.chunks for c in cc)
    if trim:
        return da.overlap.trim_internal(arr_result, depth2, boundary2)
    else:
        return arr_result


def ellipsoid(radius_z, radius_y, radius_x, dtype=np.uint8):
    """Return a ellipsoid for use as a structuring element in morphology and filtering algorithms."""
    num_z = (2 * radius_z + 1) * 1j
    num_y = (2 * radius_y + 1) * 1j
    num_x = (2 * radius_x + 1) * 1j
    grid_z, grid_y, grid_x = np.mgrid[
        -radius_z:radius_z:num_z, -radius_y:radius_y:num_y, -radius_x:radius_x:num_x
    ]
    distance_sq = (
        (grid_z / radius_z) ** 2 + (grid_y / radius_y) ** 2 + (grid_x / radius_x) ** 2
    )
    return np.array(distance_sq <= 1, dtype=dtype)


def proj(arr, axis, keepdims=False):
    """Returns first non-zero element along given axis for numpy or dask array."""

    def first_nonzero(a):
        return a[np.argmax(a != 0)]

    result = np.apply_along_axis(first_nonzero, axis, arr)
    if keepdims:
        # expand_dims not implemented for dask array.
        # result = np.expand_dims(result, axis)
        result = result.reshape(arr.shape[:axis] + (1,) + arr.shape[axis + 1 :])
    return result
