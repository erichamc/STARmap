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
