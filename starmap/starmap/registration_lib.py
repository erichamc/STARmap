"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr
from skimage import registration

from starmap import registration_utils, utils


class RegistrationError(Exception):
    """Error during registration of data rounds to each other."""


# def register_two_pass(data,
#                       round_base,
#                       stain_base,
#                       z_slice,
#                       chunks0,
#                       chunks1,
#                       depth0,
#                       depth1,
#                       smooth_factor=None,
#                       upsample_factor=1):
#     """Register using an approximate 1st pass on a thin z-slice, followed by a detailed 2nd pass on the full dataset."""
#     if chunks0[0] != -1 or chunks1[0] != -1:
#         raise ValueError('Registration not configured for using >1 z-chunks: 1st pass = %s, 2nd pass = %s' %
#                          (chunks0, chunks1))

#     data = data.chunk({'z': chunks0[0], 'y': chunks0[1], 'x': chunks0[2]})
#     data_init, so_init, ss_init = register(data,
#                                            round_base,
#                                            stain_base,
#                                            depth0,
#                                            smooth_factor,
#                                            upsample_factor=1,
#                                            z_slice=z_slice)

#     data_init = data_init.fillna(100)

#     data_init = data_init.chunk({'z': chunks1[0], 'y': chunks1[1], 'x': chunks1[2]})
#     data_reg, so_final, ss_final = register(data_init, round_base, stain_base, depth1, smooth_factor, upsample_factor)

#     so_init.name = 'shifts_orig_init'
#     so_final.name = 'shifts_orig_final'
#     ss_init.name = 'shifts_smoot_init'
#     ss_final.name = 'shifts_smooth_final'

#     return [data_init, data_reg], [so_init, so_final], [ss_init, ss_final]


def get_chn(channel_base, rnd):
    if len(channel_base) == 1:
        return channel_base[0]
    return channel_base[rnd]


def register_simple(data, round_base, stain_base, depth, smooth_factor=None, upsample_factor=1):
    if depth[0] != 0:
        raise ValueError('Registration not configured for using non-zero z-depth: %s' % str(depth))
    data = data.chunk({'round': 1, 'channel': -1, 'z': -1})

    # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
    # is smaller than the requested depth.
    orig_chunks = data.chunks
    data = utils.rechunk_for_depth(data, {'z': depth[0], 'y': depth[1], 'x': depth[2]})

    encoding = data['encoding'].where(data['encoding'] == stain_base, drop=True)
    channel_base = encoding['channel'].values

    data_base = data.sel(round=round_base, channel=get_chn(channel_base, round_base))

    depth_full = (0, 0) + tuple(depth)

    result = da.map_overlap(align_chunk,
                            data.data,
                            data_base.data,
                            dtype=data.dtype,
                            depth=[depth_full, depth],
                            channel_base=channel_base,
                            upsample_factor=1)
    result = xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)
    result = result.chunk(orig_chunks)
    result = result.chunk({'channel': 1})  # May not be necessary

    processing = {
        'name': 'register',
        'round_base': round_base,
        'stain_base': stain_base,
        'depth': depth,
        'shift_smooth': smooth_factor,
        'upsample_factor': upsample_factor
    }

    if 'processing' not in result.attrs:
        result.attrs['processing'] = []
    result.attrs['processing'].append(processing)
    return result


def align_chunk(chunk, template, channel_base, upsample_factor, block_info=None):
    location = block_info[0]['array-location']

    # The round slice should be size 1.
    rnd_start, rnd_end = location[0]
    assert rnd_end - rnd_start == 1

    channel_base = get_chn(channel_base, rnd_start)

    chunk = chunk.squeeze(axis=0)
    chunk_base = chunk[channel_base]
    assert chunk_base.ndim == 3, chunk_base.ndim

    shift = registration.phase_cross_correlation(template,
                                                 chunk_base,
                                                 upsample_factor=upsample_factor,
                                                 return_error=False)
    result = np.stack([registration_utils.nd_shift(chunk_chn, shift, cval=np.nan) for chunk_chn in chunk])
    return np.expand_dims(result, 0)  # Add back the squeezed out round dimension.


def register(data, round_base, stain_base, depth, smooth_factor=None, upsample_factor=1):
    """Shift full DataArray uniformly across channels, based on registration of single channel to base image.

    See `calculate_shifts` and `apply_shifts` for details about registration.

    Parameters
    ----------
    data : xarray.DataArray of shape (round, channel, z, y, x)
        Data array to be registered.  All channels are shifted uniformly.
    round_base : int
        Round to register other data against.
    stain_base : str
        Name of the stain to use for registering rounds
    depth : tuple of int of size 3
        Number of pixels each parallel block should share with its neighbors when applying shifts (z, y, x).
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
    if depth[0] != 0:
        raise ValueError('Registration not configured for using non-zero z-depth: %s' % str(depth))
    data = data.chunk({'round': 1, 'z': -1})

    # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
    # is smaller than the requested depth.
    orig_chunks = data.chunks
    data = utils.rechunk_for_depth(data, {'z': depth[0], 'y': depth[1], 'x': depth[2]})

    data_stain_base = []
    for rnd in data['round']:
        # Cannot select directly on encoding since it is based on a multi-index, so must do these gymnastics to selection on channel:
        # return data.sel(round=rnd, encoding=stain_base)
        data_rnd = data.sel(round=rnd)
        encoding = data_rnd['encoding'].where(data_rnd['encoding'] == stain_base, drop=True)
        channel_base = encoding['channel'].item()
        data_rnd_chn = data_rnd.sel(channel=channel_base)
        if rnd == round_base:
            data_base = data_rnd_chn
        data_stain_base.append(data_rnd_chn)
    data_stain_base = xr.concat(data_stain_base, dim='round')

    shifts_orig = calculate_shifts(data_base, data_stain_base, upsample_factor)

    # TODO: Setup smoothing to work with z-chunks, too.
    smoothing_chunks = {'round_chunk': 1, 'z_chunk': 1, 'y_chunk': -1, 'x_chunk': -1, 'shift': -1}
    shifts_smoothed = registration_utils.smooth_shifts(shifts_orig, smoothing_chunks, smooth_factor)

    shifts = shifts_smoothed.sel(shift=[0, 1, 2])  # Select out the 3-d shift values (ignore error + phase terms)
    data_registered = apply_shifts(data, shifts, depth)
    data_registered = data_registered.chunk(orig_chunks)

    data_registered = data_registered.chunk({'round': 1, 'channel': -1, 'z': -1})

    results = data_registered, shifts_orig, shifts_smoothed

    processing = {
        'name': 'register',
        'round_base': round_base,
        'stain_base': stain_base,
        'depth': depth,
        'shift_smooth': smooth_factor,
        'upsample_factor': upsample_factor
    }

    for result in results:
        if 'processing' not in result.attrs:
            result.attrs['processing'] = []
        result.attrs['processing'].append(processing)
    return results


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
    assert data.dims == ('round', 'z', 'y', 'x'), 'Data dimensions are %s' % str(data.dims)
    assert base.chunks == data.chunks[1:]
    data = data.chunk({'round': 1})

    # TODO: Use xr.apply_ufunc
    shifts = da.map_blocks(calculate_shifts_chunk,
                           base.data,
                           data.data,
                           dtype=np.float32,
                           chunks=(1, 1, 1, 1, 5),
                           new_axis=4,
                           upsample_factor=upsample_factor)
    # TODO: Create descriptive coordinates for shift
    dims = ['round_chunk', 'z_chunk', 'y_chunk', 'x_chunk', 'shift']
    coords = [(dim, range(shape)) for dim, shape in zip(dims, shifts.shape)]
    return xr.DataArray(shifts, coords=coords, name='shifts')


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    chunk = chunk.squeeze(axis=0)
    # TODO: re-enable error once it is understood why the error calculation can fail
    shift = registration.phase_cross_correlation(chunk_base, chunk, upsample_factor=upsample_factor, return_error=False)
    error = 0
    diffphase = 0
    result = np.concatenate((shift, [error], [diffphase]))  # shape = (5,)
    # Add the round_chunk, z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(result, (0, 1, 2, 3))  # shape = (1, 1, 1, 1, 5)


def apply_shifts(data, shifts, depth):
    """Apply chunked shifts to each channel of the data.

    Parameters
    ----------
    data: xarray.DataArray of shape (round, channels, z, y, x)
       Needs to have 3-d chunking that matches the z_chunk, y_chunks, x_chunks dimensions of `shifts`
    shifts: nd.array of shape (channels, z_chunks, y_chunks, x_chunks, 3)
    depth : tuple of int of size 3
        Number of pixels each parallel block should share with its neighbors when applying shifts (z, y, x).

    Returns
    -------
    xarray.DataArray with same shape as `data`
    """
    data = data.chunk({'round': 1, 'channel': -1})

    # Chunk to do each chunk of each round indepedently.
    shifts = shifts.chunk({'round_chunk': 1, 'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'shift': -1})

    depth = (0, 0) + tuple(depth)

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so the extra dimensions are easily squeezable in the
    #               called function.
    # TODO: Use xr.apply_ufunc
    result = utils.blockwise_overlap(registration_utils.apply_shift_chunk_rczyx,
                                     'rczyx',
                                     data.data,
                                     'rczyx',
                                     shifts.data,
                                     'rzyxs',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)
