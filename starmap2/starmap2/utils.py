import dask.array as da
import numpy as np


def rechunk_for_depth(data, dim, depth):
    """Rechunk so that smallest chunk is greater than depth."""
    idx = data.dims.index(dim)
    chunks = data.chunks[idx]
    chunk_min = min(chunks)
    if chunk_min < depth:
        size = len(data.coords[dim])
        num_chunks = len(chunks)
        new_chunksize = int(np.ceil(size / num_chunks))
        new_chunking = {dim: new_chunksize}
        print('Re-chunking to avoid small chunks in registration: %s' % new_chunking)
        data = data.chunk(new_chunking)
        chunk_min = min(data.chunks[idx])
        if chunk_min < depth:
            # TODO: If this becomes an issue, can decrease the number of chunks.
            raise ValueError('Depth (%s) is greater than a rechunked %s-dimension size (%s)' % (depth, dim, chunk_min))
    return data


def da_rechunk_for_depth(data, dim, depth):
    """Rechunk so that smallest chunk is greater than depth."""
    chunks = data.chunks[dim]
    chunk_min = min(chunks)
    if chunk_min < depth:
        size = data.shape[dim]
        num_chunks = len(chunks)
        new_chunksize = int(np.ceil(size / num_chunks))
        new_chunking = {dim: new_chunksize}
        print('Re-chunking to avoid small chunks in registration: %s' % new_chunking)
        data = data.rechunk(new_chunking)
        chunk_min = min(data.chunks[dim])
        if chunk_min < depth:
            # TODO: If this becomes an issue, can decrease the number of chunks.
            raise ValueError('Depth (%s) is greater than a rechunked %s-dimension size (%s)' % (depth, dim, chunk_min))
    return data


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
