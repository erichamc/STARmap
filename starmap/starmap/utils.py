import dask.array as da
import numpy as np
import xarray as xr


def max_z(arr):
    """Like xr.DataArray.max('z'), expect keeps z as a size-1 dimension for display purposes."""
    dims = arr.dims
    # Transpose is needed because expand_dims puts z into the first slot, changing the order of the
    # dimensions.
    arr_max = arr.max('z', keep_attrs=True).expand_dims('z').transpose(*dims)
    return arr_max.chunk({'channel': -1, 'x': 1024, 'y': 1024})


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


def wrap_xr(data, channels, resolution):

    data = da.stack([data for _ in range(len(channels))])
    data = data[None]

    coords = {
        'round': [0],
        'channel': channels,
        'z': range(data.shape[2]),
        'y': range(data.shape[3]),
        'x': range(data.shape[4]),
    }
    for coord in ['encoding', 'display', 'fluorophore', 'kind']:
        coords[coord] = ('channel', [f'{coord}_{chn}' for chn in channels])

    arr = xr.DataArray(data,
                       dims=['round', 'channel', 'z', 'y', 'x'],
                       coords=coords,
                       attrs={'resolution': resolution},
                       name='image')

    return arr
