"""Common utility functions."""
import logging
from concurrent.futures import CancelledError

import dask
import dask.array as da
import numpy as np
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

logger = logging.getLogger(__name__)


@retry(
    retry=(retry_if_exception_type(CancelledError) | retry_if_exception_type(OSError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def compute(*args, **kwargs):
    """Run dask.compute with retries for CancelledErrors."""
    return dask.compute(*args, **kwargs)

@retry(
    retry=(retry_if_exception_type(CancelledError) | retry_if_exception_type(OSError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def submit(client, fn, args, workers):
    return client.submit(fn, args, workers=workers)

@retry(
    retry=(retry_if_exception_type(CancelledError) | retry_if_exception_type(OSError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def gather(client, tasks):
    return client.gather(tasks)

@retry(
    retry=(retry_if_exception_type(CancelledError) | retry_if_exception_type(OSError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def wait(client, tasks):
    return client.wait(tasks)

def df_filter(df, rounds, channels, suffix=""):
    rounds = list(set(rounds))
    channels = list(set(channels))
    return df[df["round" + suffix].isin(rounds) & df["channel" + suffix].isin(channels)]


def trim_small_chunks(chunks, min_chunks):
    """Trim small edge chunks from a dataset.

    Parameters
    ----------
    chunks: tuple of tuples
        Dask chunk sizes.  Length is number of dimensions.
    min_chunks: tuple of ints
        Minimum edge chunk size.  Edge chunks smaller than this are removed,
        unless they are the only chunk in given dimension.  Length is the
        number of dimensions.
    Returns
    -------
    shape: tuple with same length as `chunks`
        Original data with edge chunks possibly removed.
    """
    assert len(chunks) == len(min_chunks)
    if not da.core._check_regular_chunks(chunks):
        raise ValueError("Cannot trim chunks with irregular chunking: %s" % chunks)

    return tuple(get_limit(c, m) for c, m in zip(chunks, min_chunks))


def get_limit(chunks, min_chunk):
    if len(chunks) > 1:
        if chunks[-1] < min_chunk:
            return np.sum(chunks[:-1])
    return np.sum(chunks)

def get_central_fovs(layout):
    """Return central fov(s) from a layout matrix"""
    _, sy, sx = layout.shape

    if sy == 1:
        wy1, wy2 = (0, 1)
    elif (sy % 2) == 0:
        wy1, wy2 = (sy//2)-1, (sy//2)+1
    else:
        wy1, wy2 = np.int(np.floor(sy/2))-1, np.int(np.floor(sy/2))+1

    if sx == 1:
        wx1, wx2 = (0, 1)
    elif (sx % 2) == 0:
        wx1, wx2 = (sx//2)-1, (sx//2)+1
    else:
        wx1, wx2 = np.int(np.floor(sx/2))-1, np.int(np.floor(sx/2))+1

    return layout[:, wy1:wy2, wx1:wx2].flatten().astype('str')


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