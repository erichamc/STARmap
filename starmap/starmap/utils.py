import dask.array as da
import numpy as np


def max_z(arr):
    """Like xr.DataArray.max('z'), expect keeps z as a size-1 dimension for display purposes."""
    dims = arr.dims
    # Transpose is needed because expand_dims puts z into the first slot, changing the order of the
    # dimensions.
    arr_max = arr.max('z', keep_attrs=True).expand_dims('z').transpose(*dims)
    return arr_max.chunk({'channel': -1, 'x': 1024, 'y': 1024})


def rechunk_for_depth(data, depth):
    """Rechunk so that smallest chunk is greater than depth."""
    diff = set(depth.keys()) - set(data.dims)
    if diff:
        raise ValueError('Depth has keys not in dataset: %s' % str(diff))

    chunks_final = {}
    for dim, chunks_dim in zip(data.dims, data.chunks):
        if dim in depth:
            depth_dim = depth[dim]
            chunks_final[dim] = _rechunk_for_depth(chunks_dim, depth_dim)
    return data.chunk(chunks_final)


def da_rechunk_for_depth(data, depth):
    """Rechunk so that smallest chunk is greater than depth."""
    depth = da.overlap.coerce_depth(data.ndim, depth)
    chunks_final = {}
    for dim, chunks_dim in enumerate(data.chunks):
        if dim in depth:
            depth_dim = depth[dim]
            chunks_final[dim] = _rechunk_for_depth(chunks_dim, depth_dim)
    return data.rechunk(chunks_final)


def _rechunk_for_depth(chunks, depth):
    if len(chunks) == 1:
        return chunks
    if chunks[-1] >= depth:
        return chunks

    total = sum(chunks)
    num_chunks = len(chunks)

    excess = total - depth * num_chunks
    if excess < 0:
        raise RuntimeError('Number of chunks inadequate.  Total=%d, depth=%d, num_chunks=%d' %
                           (total, depth, num_chunks))

    diff = chunks[0] - depth
    num_full_chunks = excess // diff

    leftover = excess - num_full_chunks * diff

    chunks_new = (chunks[0], ) * num_full_chunks
    if leftover:
        chunks_new += (depth + leftover, )
        chunks_new += (depth, ) * (num_chunks - num_full_chunks - 1)
    else:
        chunks_new += (depth, ) * (num_chunks - num_full_chunks)

    # Put some basic checks in place
    assert sum(chunks_new) == total
    assert (np.array(chunks_new) >= depth).all()

    return chunks_new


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


# Adapted from dask.array.map_overlap
def map_overlap_multi2(func, arr, aux, depth, boundary=None, trim=True, **kwargs):
    """Variation on map_overlap that maps both the data array and the aux data, with overlaps in both arrays."""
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

    assert all(type(c) is int for cc in aux.chunks for c in cc)
    aux_overlap = da.overlap.overlap(aux, depth=depth2, boundary=boundary2)
    assert all(type(c) is int for cc in aux_overlap.chunks for c in cc)

    arr_result = da.map_blocks(func, arr_overlap, aux_overlap, **kwargs)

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


def ellipsoid(radius_z, radius_y, radius_x, dtype=np.uint8):
    """Return a ellipsoid for use as a structuring element in morphology and filtering algorithms."""
    num_z = (2 * radius_z + 1) * 1j
    num_y = (2 * radius_y + 1) * 1j
    num_x = (2 * radius_x + 1) * 1j
    grid_z, grid_y, grid_x = np.mgrid[-radius_z:radius_z:num_z, -radius_y:radius_y:num_y, -radius_x:radius_x:num_x]
    distance_sq = (grid_z / radius_z)**2 + (grid_y / radius_y)**2 + (grid_x / radius_x)**2
    return np.array(distance_sq <= 1, dtype=dtype)
