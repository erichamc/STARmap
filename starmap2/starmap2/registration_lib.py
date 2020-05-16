"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr
from skimage import feature

from starmap2 import registration_utils, utils


def register_all(data, round_base, dapi_channels, depth_xy, upsample_factor=1):
    data_dapi = data[round_base].sel(round=round_base, channel=dapi_channels[round_base])
    data_reg = {}
    for rnd, arr in data.items():
        if rnd == round_base:
            data_reg[rnd] = {'registered': arr}
        else:
            data_reg[rnd] = register(data_dapi, arr, dapi_channels, depth_xy, upsample_factor=upsample_factor)
    return data_reg


def register(base, data, round_channel_map, depth_xy, depth_z=0, shift_smooth=None, upsample_factor=1):
    """Shift full DataArray uniformly across channels, based on registration of single channel to base image.

    See `calculate_shifts` and `apply_shifts` for details about registration.

    Parameters
    ----------
    base : xarray.DataArray of shape (z, y, x)
        Base image against which to register channel `channel` of `data`
    data : xarray.DataArray of shape (round, channels, z, y, x)
        Data array to be registered.  All channels are shifted uniformly.
    round_channel_map : Dictonary of int to int
        Map from round number to the channel to use for registration of that round.
    depth_xy : int
        Number of pixels each parallel block should share with its neighbors when applying shifts.
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.
    shift_smooth: float (between 0 and 1)
        Smoothing parameter for spline fit of spatial distribution of tile shift offsets.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    registration_info : dict
        Dictionary with string keys:
            'registered': xarray.DataArray with same shape as `data`
            'shifts_orig': array - see `calculate_shifts` for details on its contents
            'shifts_smooth': array - shifts after smoothing spatially across dataset
    """
    data_registered_list = []
    shifts_orig_list = []
    shifts_smooth_list = []

    for rnd in data.coords['round'].values:
        data_rnd = data.sel(round=rnd)
        channel = round_channel_map[rnd]

        shifts_orig = calculate_shifts(base, data_rnd.sel(channel=channel), upsample_factor)
        if shift_smooth:
            raise NotImplementedError('Have not implement shift smoothing in registration')
        else:
            shifts_smoothed = shifts_orig

        # Select the 3-d vector of shifts, dropping the error and diffphase.
        shifts = shifts_smoothed.sel(shift=[0, 1, 2])

        data_registered = apply_shifts(data_rnd, shifts, depth_xy, depth_z)

        shifts_orig_list.append(shifts_orig)
        shifts_smooth_list.append(shifts_smoothed)
        data_registered_list.append(data_registered)

    return {
        'registered': xr.concat(data_registered_list, dim='round'),
        'shifts_orig': xr.concat(shifts_orig_list, dim='round'),
        'shifts_smooth': xr.concat(shifts_smooth_list, dim='round'),
    }


def calculate_shifts(base, data, upsample_factor=1):
    """Calculate per-chunk shifts between base and data.

    Parameters
    ----------
    base: xarray.DataArray of shape (z, y, x)
        Base image for registration.
    data: xarray.DataArray of shape (z, y, x)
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
    assert data.dims == ('z', 'y', 'x'), 'Data dimensions are %s' % str(data.dims)
    assert base.chunks == data.chunks
    shifts = da.map_blocks(calculate_shifts_chunk,
                           base.data,
                           data.data,
                           dtype=np.float32,
                           chunks=(1, 1, 1, 5),
                           new_axis=3,
                           upsample_factor=upsample_factor)
    # TODO: Create descriptive coordinates for shift
    dims = ['z_chunk', 'y_chunk', 'x_chunk', 'shift']
    coords = [(dim, range(shape)) for dim, shape in zip(dims, shifts.shape)]
    return xr.DataArray(shifts, coords=coords, name='shifts')


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    shift, error, diffphase = feature.register_translation(chunk_base, chunk, upsample_factor=upsample_factor)
    result = np.concatenate((shift, [error], [diffphase]))
    # Add  the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(result, (0, 1, 2))  # shape = (1, 1, 1, 5)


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
    data = data.chunk({'channel': 1})
    shifts = shifts.chunk({'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'shift': -1})

    depth = (0, depth_z, depth_xy, depth_xy)
    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    assert data.dims == ('channel', 'z', 'y', 'x')

    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so we can just squeeze out the extra dimensions.
    result = utils.blockwise_overlap(registration_utils.apply_shift_chunk,
                                     'czyx',
                                     data.data,
                                     'czyx',
                                     shifts.data,
                                     'zyxs',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)
