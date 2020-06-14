"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr
from skimage import registration

from starmap2 import registration_utils, utils


class RegistrationError(Exception):
    """Error during registration of data rounds to each other."""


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
    data_registered_list = []
    shifts_orig_list = []
    shifts_smooth_list = []

    if depth_z != 0:
        raise ValueError('depth_z not yet implemented')

    # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
    # is smaller than the requested depth.
    for dim in ['x', 'y']:
        idx = data_stitch.dims.index(dim)
        chunks = data_stitch.chunks[idx]
        chunk_min = min(chunks)
        if chunk_min < depth_xy:
            size = len(data_stitch.coords[dim])
            num_chunks = len(chunks)
            new_chunksize = int(np.ceil(size / num_chunks))
            new_chunking = {dim: new_chunksize}
            print('Re-chunking to avoid small chunks in registration: %s' % new_chunking)
            data_stitch = data_stitch.chunk(new_chunking)
            chunk_min = min(data_stitch.chunks[idx])
            if chunk_min < depth_xy:
                # TODO: If this becomes an issue, can decrease the number of chunks.
                raise RegistrationError('Depth (%s) is greater than the %s-dimension size (%s)' % (depth_xy, dim, size))

    # Cannot slice directly on non-indexed dimension `encoding`, so use where clause instead.
    # https://github.com/pydata/xarray/issues/2028
    data_base = data.sel(round=round_base)
    data_base = data_base.where(data_base.coords['encoding'] == stain_base, drop=True)
    data_base = data_base.squeeze('channel')
    # data_base = data.sel(round=round_base, encoding=stain_base)

    # Is there a way to directly get the unique values of round?
    for rnd in np.unique(data.coords['round'].values):
        data_rnd = data.sel(round=rnd)

        if rnd == round_base:
            data_registered_list.append(data_rnd.expand_dims(round=[rnd]))
            continue

        # See same issue above
        data_rnd_base = data_rnd.where(data_rnd.coords['encoding'] == stain_base, drop=True)
        data_rnd_base = data_rnd_base.squeeze('channel')
        # data_rnd_base = data_rnd.sel(stain=stain_base)

        shifts_orig = calculate_shifts(data_base, data_rnd_base, upsample_factor)
        smoothing_chunks = {'z_chunk': -1, 'y_chunk': -1, 'x_chunk': -1, 'shift': 1}
        shifts_smoothed = registration_utils.smooth_shifts(shifts_orig, smoothing_chunks, smooth_factor)

        # Select the 3-d vector of shifts, dropping the error and diffphase.
        shifts = shifts_smoothed.sel(shift=[0, 1, 2])
        data_registered = apply_shifts(data_rnd, shifts, depth_xy, depth_z)

        # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
        # Otherwise, the code may produce a
        # NotImplementedError: Can not use auto rechunking with object dtype. We are unable to
        #                      estimate the size in bytes of object data
        for name, coord in data_registered.coords.items():  # pylint: disable=no-member
            if isinstance(coord.data, da.Array):
                data_registered.coords[name] = data_registered.coords[name].compute(scheduler='synchronous')

        shifts_orig_list.append(shifts_orig.expand_dims(round=[rnd]))
        shifts_smooth_list.append(shifts_smoothed.expand_dims(round=[rnd]))
        data_registered_list.append(data_registered.expand_dims(round=[rnd]))

    def finagle(objs):
        objs = [o.stack(volume=('round', 'channel')).transpose('volume', ...) for o in objs]
        return xr.concat(objs, dim='volume')

    data_reg_arr = finagle(data_registered_list)
    shift_orig_arr = xr.concat(shifts_orig_list, dim='round')
    shift_smooth_arr = xr.concat(shifts_smooth_list, dim='round')

    results = data_reg_arr, shift_orig_arr, shift_smooth_arr

    for result in results:
        if 'processing' not in result:
            result.attrs['processing'] = []
        result.attrs['processing'].append({
            'name': 'register',
            'round_base': round_base,
            'stain_base': stain_base,
            'depth_xy': depth_xy,
            'depth_z': depth_z,
            'shift_smooth': smooth_factor,
            'upsample_factor': upsample_factor
        })
    return results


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
    shift, error, diffphase = registration.phase_cross_correlation(chunk_base, chunk, upsample_factor=upsample_factor)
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
    assert data.dims == ('channel', 'z', 'y', 'x'), 'Data dimensions are %s' % (data.dims, )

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
                                     max_shift_zyx=(depth_z, depth_xy, depth_xy),
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    result = xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)

    # This code messes up the chunking on round_base, so need to make it uniform.
    return result.chunk({'channel': -1})
