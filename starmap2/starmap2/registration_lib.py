"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr
from skimage import registration

from starmap2 import registration_utils, utils


class RegistrationError(Exception):
    """Error during registration of data rounds to each other."""


# def register_simple(data, round_base, stain_base, depth_xy, depth_z=0, upsample_factor=1):
#     # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
#     # is smaller than the requested depth.
#     data = rechunk(data, 'x', depth_xy)
#     data = rechunk(data, 'y', depth_xy)
#     data = rechunk(data, 'z', depth_z)

#     data_stain_base = data.where(data.coords['encoding'] == stain_base, drop=True)

#     rnd_coords = data_stain_base.coords['round']
#     if len(np.unique(rnd_coords)) != len(rnd_coords):
#         raise RegistrationError('Registration stain not found in every round')

#     data_base = data_stain_base.sel(round=round_base).squeeze('channel')

#     data_registered = register_simple2(data_base, data, stain_base, upsample_factor, depth_xy, depth_z)

#     processing = {
#         'name': 'register',
#         'round_base': round_base,
#         'stain_base': stain_base,
#         'depth_xy': depth_xy,
#         'depth_z': depth_z,
#         'shift_smooth': -1,
#         'upsample_factor': upsample_factor,
#     }
#     if 'processing' not in data_registered:
#         data_registered.attrs['processing'] = []
#     data_registered.attrs['processing'].append(processing)

#     return data_registered, None, None

# def register_simple2(data_base, data, stain_base, upsample_factor, depth_xy, depth_z):
#     depth = (depth_z, depth_xy, depth_xy)
#     depth_full = (0, 0) + depth
#     result = da.overlap(calc_and_do_shift,
#                         data_base.data,
#                         data.data,
#                         depth=[depth, depth_full],
#                         dtype=data_base.dtype,
#                         chn_base=chn_base,
#                         upsample_factor=upsample_factor)
#     return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)

# def calc_and_do_shift(chunk_base, chunk, chn_base, upsample_factor):
#     chunk_stain = chunk[0, chn_base]
#     shift, _, _ = registration.phase_cross_correlation(chunk_base, chunk_stain, upsample_factor=upsample_factor)
#     result = np.stack(registration_utils.nd_shift(data_rnd, shift, cval=np.nan) for data_rnd in chunk[0])
#     return np.expand_dims(result)  # Add back in round dimension


def register(data, round_base, stain_base, depth_xy, depth_z=0, smooth_factor=None, upsample_factor=1):
    """Shift full DataArray uniformly across channels, based on registration of single channel to base image.

    See `calculate_shifts` and `apply_shifts` for details about registration.

    Parameters
    ----------
    data : xarray.DataArray of shape (round, channels, z, y, x)
        Data array to be registered.  All channels are shifted uniformly.
    round_base : int
        Round to register other data against.
    stain_base : str
        Name of the stain to use for registering rounds
    depth_xy : int
        Number of pixels each parallel block should share with its neighbors when applying shifts.
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.
    smooth_factor: float (between 0 and 1)
        Smoothing parameter for spline fit of spatial distribution of tile shift offsets.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    registration_info : tuple of size 3
        data_reg : xarray.DataArray with same shape as `data`
        shifts_orig: array - see `calculate_shifts` for details on its contents
        shifts_smooth: array - shifts_orig after smoothing spatially across dataset
    """
    # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
    # is smaller than the requested depth.
    data = rechunk(data, 'x', depth_xy)
    data = rechunk(data, 'y', depth_xy)
    data = rechunk(data, 'z', depth_z)

    data_stain_base = data.where(data.coords['encoding'] == stain_base, drop=True)

    rnd_coords = data_stain_base.coords['round']
    if len(np.unique(rnd_coords)) != len(rnd_coords):
        raise RegistrationError('Registration stain not found in every round')

    data_base = data_stain_base.sel(round=round_base).squeeze('channel')

    shifts_orig = calculate_shifts(data_base, data_stain_base, upsample_factor)

    # TODO: Setup smoothing to work with z-chunks, too.
    smoothing_chunks = {'volume_chunk': 1, 'z_chunk': 1, 'y_chunk': -1, 'x_chunk': -1, 'shift': -1}
    shifts_smoothed = registration_utils.smooth_shifts(shifts_orig, smoothing_chunks, smooth_factor)

    shifts = shifts_smoothed.sel(shift=[0, 1, 2])  # Select out the 3-d shift values (ignore error + phase terms)
    data_registered = apply_shifts(data, shifts, depth_xy, depth_z)

    results = data_registered, shifts_orig, shifts_smoothed

    processing = {
        'name': 'register',
        'round_base': round_base,
        'stain_base': stain_base,
        'depth_xy': depth_xy,
        'depth_z': depth_z,
        'shift_smooth': smooth_factor,
        'upsample_factor': upsample_factor
    }

    for result in results:
        if 'processing' not in result.attrs:
            result.attrs['processing'] = []
        result.attrs['processing'].append(processing)
    return results


def rechunk(data, dim, depth):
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
            raise RegistrationError('Depth (%s) is greater than the %s-dimension size (%s)' % (depth, dim, size))
    return data


def calculate_shifts(base, data, upsample_factor=1):
    """Calculate per-chunk shifts between base and data.

    Parameters
    ----------
    base: xarray.DataArray of shape (channel, z, y, x)  [length of channel dim is 1]
        Base image for registration.
    data: xarray.DataArray of shape (volume, z, y, x)
        Target image for registration.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shift_info : array chunked like `data`, carrying registration data: (3d shift, error, diffphase)
    """
    # Need dask since xarray.map_blocks does not support changing chunks or axes.
    # Verify dimension ordering before dropping out of xarray into dask.
    assert base.dims == ('z', 'y', 'x'), 'Base dimensions are %s' % str(base.dims)
    assert data.dims == ('volume', 'z', 'y', 'x'), 'Data dimensions are %s' % str(data.dims)
    assert base.chunks == data.chunks[1:]
    data = data.chunk({'volume': 1})

    shifts = da.map_blocks(calculate_shifts_chunk,
                           base.data,
                           data.data,
                           dtype=np.float32,
                           chunks=(1, 1, 1, 1, 5),
                           new_axis=4,
                           upsample_factor=upsample_factor)
    # TODO: Create descriptive coordinates for shift
    dims = ['volume_chunk', 'z_chunk', 'y_chunk', 'x_chunk', 'shift']
    coords = [(dim, range(shape)) for dim, shape in zip(dims, shifts.shape)]
    return xr.DataArray(shifts, coords=coords, name='shifts')


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    chunk = chunk.squeeze(axis=0)
    shift, error, diffphase = registration.phase_cross_correlation(chunk_base, chunk, upsample_factor=upsample_factor)
    result = np.concatenate((shift, [error], [diffphase]))  # shape = (5,)
    # Add the round_chunk, z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(result, (0, 1, 2, 3))  # shape = (1, 1, 1, 1, 5)


def apply_shifts(data, shifts, depth_xy, depth_z):
    """Apply chunked shifts to each channel of the data.

    Parameters
    ----------
    data: xarray.DataArray of shape (channels, z, y, x)
       Needs to have 3-d chunking that matches the z_chunk, y_chunks, x_chunks dimensions of `shifts`
    shifts: nd.array of shape (channels, z_chunks, y_chunks, x_chunks, 3)
    depth_xy : int
        Number of pixels each parallel chunk should share with its xy neighbors when applying shifts.
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.

    Returns
    -------
    xarray.DataArray with same shape as `data`
    """
    # Verify the rounds are in sorted order and go from 0....N
    rnd_coords = data.coords['round']
    assert list(sorted(rnd_coords.values)) == list(rnd_coords.values)
    unique_rounds = np.unique(rnd_coords.values)
    assert list(unique_rounds) == list(range(len(unique_rounds)))

    vol_chunks = np.bincount(data.coords['round'])
    data = data.chunk({'volume': tuple(vol_chunks)})

    # Chunk to do each chunk of each volume indepedently.
    shifts = shifts.chunk({'volume_chunk': 1, 'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'shift': -1})

    depth = (0, depth_z, depth_xy, depth_xy)
    assert data.dims == ('volume', 'z', 'y', 'x'), 'Data dimensions are %s' % (data.dims, )

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so the extra dimensions are easily squeezable in the
    #               called function.
    result = utils.blockwise_overlap(registration_utils.apply_shift_chunk_vzyx,
                                     'vzyx',
                                     data.data,
                                     'vzyx',
                                     shifts.data,
                                     'vzyxs',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)
