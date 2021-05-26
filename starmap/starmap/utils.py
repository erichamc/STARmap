"""Common utility functions."""

import dask.array as da
import dask.graph_manipulation as dgm
import numpy as np


def max_z(arr):
    """Like xr.DataArray.max('z'), expect keeps z as a size-1 dimension for display purposes."""
    dims = arr.dims
    # Transpose is needed because expand_dims puts z into the first slot, changing the order of the
    # dimensions.
    arr_max = arr.max("z", keep_attrs=True).expand_dims("z").transpose(*dims)
    return arr_max.chunk({"channel": -1, "x": 1024, "y": 1024})


def df_filter(df, round_start, round_stop, channels, suffix=""):
    rounds = list(range(round_start, round_stop))
    channels = list(channels)
    return df[df["round" + suffix].isin(rounds) & df["channel" + suffix].isin(channels)]


def trim_small_chunks(data, resolution_zyx_nm, min_chunk_um):
    """Trim small edge chunks from a dataset.

    Parameters
    ----------
    data: 5-d dask.Array-like
        Dimensions are (round, channel, z, y, x)
    resolution_zyx_nm: sequence of length 3
        Voxel resolution
    min_chunk_um: float
        Minimum edge chunk size.  Edge chunks smaller than this are removed,
        unless they are the final chunk.
    Returns
    -------
    data_trimmed: 5-d dask.Array-like
        Original data with edge chunks possibly removed.
    """
    if not da.core._check_regular_chunks(data.chunks):
        raise ValueError("Trimming chunks requires regular chunking")

    def get_max(chunks, res):
        if len(chunks) > 1:
            chunks_um = chunks[-1] * res / 1000
            if chunks_um < min_chunk_um:
                return np.sum(chunks[:-1])
        return None

    z_max = get_max(data.chunks[2], resolution_zyx_nm[0])
    y_max = get_max(data.chunks[3], resolution_zyx_nm[1])
    x_max = get_max(data.chunks[4], resolution_zyx_nm[2])
    return data[..., :z_max, :y_max, :x_max]


def map_overlap_wait(
    func, *args, depth=None, boundary=None, trim=True, align_arrays=True, **kwargs
):
    """Variation on map_overlap the completes all the overlap computations before applying func."""

    from dask.array.overlap import (
        coerce_boundary,
        coerce_depth,
        concat,
        map_blocks,
        overlap,
        trim_internal,
        unify_chunks,
    )

    # Coerce depth and boundary arguments to lists of individual
    # specifications for each array argument
    def coerce(xs, arg, fn):
        if not isinstance(arg, list):
            arg = [arg] * len(xs)
        return [fn(x.ndim, a) for x, a in zip(xs, arg)]

    depth = coerce(args, depth, coerce_depth)
    boundary = coerce(args, boundary, coerce_boundary)

    # Align chunks in each array to a common size
    if align_arrays:
        # Reverse unification order to allow block broadcasting
        inds = [list(reversed(range(x.ndim))) for x in args]
        _, args = unify_chunks(*list(concat(zip(args, inds))), warn=False)

    # Escape to map_blocks if depth is zero (a more efficient computation)
    if all([all(depth_val == 0 for depth_val in d.values()) for d in depth]):
        return map_blocks(func, *args, **kwargs)

    for i, x in enumerate(args):
        for j in range(x.ndim):
            if isinstance(depth[i][j], tuple) and boundary[i][j] != "none":
                raise NotImplementedError(
                    "Asymmetric overlap is currently only implemented "
                    "for boundary='none', however boundary for dimension "
                    "{} in array argument {} is {}".format(j, i, boundary[i][j])
                )

    def assert_int_chunksize(xs):
        assert all(type(c) is int for x in xs for cc in x.chunks for c in cc)

    assert_int_chunksize(args)
    if not trim and "chunks" not in kwargs:
        kwargs["chunks"] = args[0].chunks
    args_orig = [
        overlap(x, depth=d, boundary=b) for x, d, b in zip(args, depth, boundary)
    ]
    assert_int_chunksize(args_orig)

    args_wait = [dgm.wait_on(x) for x in args_orig]

    x = map_blocks(func, *args_wait, **kwargs)
    assert_int_chunksize([x])
    if trim:
        # Find index of array argument with maximum rank and break ties by choosing first provided
        i = sorted(enumerate(args), key=lambda v: (v[1].ndim, -v[0]))[-1][0]
        # Trim using depth/boundary setting for array of highest rank
        return trim_internal(x, depth[i], boundary[i])
    else:
        return x


# Adapted from dask.array.map_overlap
def map_overlap_multi(func, arr, aux, depth, boundary=None, trim=True, **kwargs):
    """Variation on map_overlap that maps both the data array and the aux data, with overlaps in the data array."""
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

    arr_result = da.map_blocks(func, arr_overlap, aux, **kwargs)

    assert all(type(c) is int for cc in arr_result.chunks for c in cc)
    if trim:
        return da.overlap.trim_internal(arr_result, depth2, boundary2)
    else:
        return arr_result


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
