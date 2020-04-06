import dask.array as da


# Adapted from dask.array.map_overlap
def map_overlap_multi(func, arr, aux, depth, boundary=None, trim=True, **kwargs):
    """Variation on map_overlap that maps both the data array and the aux data, with overlaps in the data array."""
    depth2 = da.overlap.coerce_depth(arr.ndim, depth)
    boundary2 = da.overlap.coerce_boundary(arr.ndim, boundary)

    for i in range(arr.ndim):
        if isinstance(depth2[i], tuple) and boundary2[i] != "none":
            raise NotImplementedError("Asymmetric overlap is currently only implemented "
                                      "for boundary='none', however boundary for dimension "
                                      "{} is {}".format(i, boundary2[i]))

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
def blockwise_overlap(func, out_ind, arr, arr_ind, aux, aux_ind, depth, boundary=None, trim=True, **kwargs):
    """Variation on map_overlap using blockwise that maps both the data array and the aux data, with overlaps in the data array."""
    depth2 = da.overlap.coerce_depth(arr.ndim, depth)
    boundary2 = da.overlap.coerce_boundary(arr.ndim, boundary)

    for i in range(arr.ndim):
        if isinstance(depth2[i], tuple) and boundary2[i] != "none":
            raise NotImplementedError("Asymmetric overlap is currently only implemented "
                                      "for boundary='none', however boundary for dimension "
                                      "{} is {}".format(i, boundary2[i]))

    assert all(type(c) is int for cc in arr.chunks for c in cc)
    arr_overlap = da.overlap.overlap(arr, depth=depth2, boundary=boundary2)
    assert all(type(c) is int for cc in arr_overlap.chunks for c in cc)

    arr_result = da.blockwise(func, out_ind, arr_overlap, arr_ind, aux, aux_ind, **kwargs)

    assert all(type(c) is int for cc in arr_result.chunks for c in cc)
    if trim:
        return da.overlap.trim_internal(arr_result, depth2, boundary2)
    else:
        return arr_result
