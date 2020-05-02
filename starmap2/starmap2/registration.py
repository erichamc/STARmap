"""Registration library."""
import csaps
import dask.array as da
import numpy as np
# TODO: Use scipy.fft or cupy.fft?
from numpy import fft
from skimage import feature
import xarray as xr

from starmap2 import utils

# TODO: Determine depth automatically from shift sizes


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def register_dapi(base, data, channel, depth_xy, shift_smooth=None, depth_z=0, upsample_factor=1):
    shifts = calculate_shifts_dapi(base, data.sel(channel=channel), upsample_factor)

    if shift_smooth:
        raise NotImplementedError('Have not implement shift smoothing in DAPI registration')
    else:
        shifts_smoothed = shifts

    data_registered = apply_shifts_dapi(data, shifts_smoothed, depth_xy, depth_z)
    return {'registered': data_registered, 'shifts_orig': shifts, 'shifts_smooth': shifts_smoothed}


def calculate_shifts_dapi(base, data, upsample_factor=1):
    # Need to drop into dask here, since xarray.map_blocks does not support changing chunks or axes.
    assert base.dims == ('z', 'y', 'x'), 'Base dimensions are %s' % base.dims
    assert data.dims == ('z', 'y', 'x'), 'Data dimensions are %s' % data.dims
    assert base.chunks == data.chunks
    shifts = da.map_blocks(calculate_shifts_dapi_chunk,
                           base.data,
                           data.data,
                           dtype=np.float32,
                           chunks=(1, 1, 1, 5),
                           new_axis=3,
                           upsample_factor=upsample_factor)
    dims = ['z_chunk', 'y_chunk', 'x_chunk', 'shift']
    coords = [(dim, range(shape)) for dim, shape in zip(dims, shifts.shape)]
    return xr.DataArray(shifts, coords=coords, name='shifts')


def calculate_shifts_dapi_chunk(chunk_base, chunk, upsample_factor=1):
    shift, error, diffphase = feature.register_translation(chunk_base, chunk, upsample_factor=upsample_factor)
    shift_info = np.zeros(5, dtype=np.float32)
    shift_info[:3] = shift
    shift_info[3] = error
    shift_info[4] = diffphase
    return shift_info[None, None, None]


def apply_shifts_dapi(data, shifts, depth_xy, depth_z):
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
    result = utils.blockwise_overlap(apply_shift_dapi_chunk,
                                     'czyx',
                                     data.data,
                                     'czyx',
                                     shifts.data,
                                     'zyxm',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


def apply_shift_dapi_chunk(data, shift):
    """Apply zyx shift to data, for use within blockwise context."""
    # Arrays are passed in with round and channel dimensions with length 1.  We remove those dimensions
    # and then add them back at the end.

    shift = shift.squeeze()
    shift = shift[:3]  # The first 3 elements are the shift vector
    if np.isnan(shift).all():
        return data

    orig_shape = data.shape
    data = data.squeeze()

    result = nd_shift(data, shift, cval=np.nan)
    return result.reshape(orig_shape)


def register_dots(data, rnd_base, chn_base, depth_xy, shift_smooth=None, depth_z=0, upsample_factor=1):
    """Apply dot-based registration to multiple datasets.  Shifts are determined from first item in dataset.

    See `calculate_shifts` and `apply_shifts` for details about registration.

    Parameters
    ----------
    data : xarray.DataArray or list of xarray.DataArray of shape (rounds, channels, z, y, x)
        Data arrays to be registered using dots.  Shifts are calculated using first element of list.
    rnd_base : int
        Round to register all other rounds against
    chn_base :
        Channel to register all other channels against
    depth_xy : int
        Number of pixels each parallel block should share with its neighbors when applying shifts.
    shift_smooth: float (between 0 and 1)
        Smoothing parameter for spline fit of spatial distribution of tile shift offsets.
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    registration_info : dict
        Dictionary with two string keys:
            'registered': xarray.DataArray with same shape as `data`, and
            'shifts': array - see `calculate_shifts` for details on its contents
    """
    if isinstance(data, xr.DataArray):
        data = [data]
    else:
        data = list(data)

    shifts = calculate_shifts(data[0], rnd_base=rnd_base, chn_base=chn_base, upsample_factor=upsample_factor)

    if shift_smooth:
        shifts_smoothed = smooth_shifts(shifts, shift_smooth)
    else:
        shifts_smoothed = shifts

    data_registered = []
    for arr in data:
        shifted = apply_shifts(arr, shifts_smoothed, depth_xy, depth_z)
        data_registered.append(shifted)

    if len(data_registered) == 1:
        data_registered = data_registered[0]
    return {'registered': data_registered, 'shifts_orig': shifts, 'shifts_smooth': shifts_smoothed}


def calculate_shifts(data, rnd_base, chn_base, upsample_factor=1):
    """Calculate shifts for each (round, channel) relative to the base round and channel.

    Two shifts are applied:
        - Intra-channel: Register rounds to round `rnd_base`
        - Inter-channel: Sums channels within round and registers each channel to `chn_base`

    Parameters
    ----------
    data: xarray.DataArray of shape (rounds, channels, z, y, x)
        Data to register
    rnd_base : int
        Round to register all other rounds against
    chn_base :
        Channel to register all other channels against
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shift_info : array chunked like `data`, with each chunk being an array of shape (nrounds, nchannels, 13):
        5: intra-channel shift (3d shift, error, diffphase)
        5: intra-round shift (3d shift, error, diffphase)
        3: final shift
    """
    # Rechunk data so that all rounds and channels for a region are chunked together.
    data = data.chunk({'round': -1, 'channel': -1})

    # Need to drop into dask here, since xarray.map_blocks does not support changing chunks or axes.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    # TODO: Convert round and channel values into indices in the numpy array.
    shifts = data.data.map_blocks(calculate_shifts_chunk,
                                  dtype=data.dtype,
                                  chunks=(data.shape[0], data.shape[1], 1, 1, 1, 3, 5),
                                  new_axis=(5, 6),
                                  rnd_base=rnd_base,
                                  chn_base=chn_base,
                                  upsample_factor=upsample_factor)
    dims = ['round', 'channel', 'z_chunk', 'y_chunk', 'x_chunk', 'kind', 'shift']
    coords = [(dim, range(shape)) for dim, shape in zip(dims, shifts.shape)]
    return xr.DataArray(shifts, coords=coords, name='shifts')


def calculate_shifts_chunk(chunk, rnd_base, chn_base, upsample_factor):
    """Calculate registration shifts for a single chunk.  See `calculate_shifts` for details."""
    # TODO: equalize?
    if chunk.ndim != 5:
        raise ValueError('Registration works on 5-d chunks (round, channel, z, y, x), but shape given is %s' %
                         chunk.shape)

    ds_intra, data_shifted = intrachannel_registration(chunk, rnd_base, upsample_factor)

    # Remove edges with nan's that were shifted in during intrachannel registration.
    shift_max = ds_intra['shift'].max(dim=['round', 'channel']).values
    shift_min = ds_intra['shift'].min(dim=['round', 'channel']).values

    shift_max = np.ceil(shift_max).astype(np.int)
    shift_min = np.floor(shift_min).astype(np.int)
    slice_z = slice(shift_max[0], data_shifted.shape[2] + shift_min[0])  # pylint: disable=unsubscriptable-object
    slice_y = slice(shift_max[1], data_shifted.shape[3] + shift_min[1])  # pylint: disable=unsubscriptable-object
    slice_x = slice(shift_max[2], data_shifted.shape[4] + shift_min[2])  # pylint: disable=unsubscriptable-object
    data_shifted = data_shifted[:, :, slice_z, slice_y, slice_x]
    num_nan = np.count_nonzero(np.isnan(data_shifted))
    if num_nan:
        raise RegistrationError('Algorithm error: Shifted edges has failed.')

    # Max project across rounds.
    ds_inter = interchannel_registration(data_shifted, chn_base, upsample_factor)

    shift_info = full_reg(ds_intra, ds_inter)

    # Need to insert dimensions of size 1, after the round and channel dims, for stacking the chunks together.
    return shift_info[:, :, None, None, None]


def intrachannel_registration(data, rnd_base, upsample_factor):
    """Register all the rounds to round rnd_base, calculating each channel independently.

    Parameters
    ----------
    data: numpy.array of shape (rounds, channels, z, y, x)
        Data to be registered
    rnd_base : int
        Round to register all other rounds against
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    registration: xr.Dataset
        Contains the shifts, error, and phase difference calculated for each round/channel in input data
    data_shifted: array with same shape as `data`
        Data after shifting for intrachannel offsets
    """
    num_rounds = data.shape[0]
    num_channels = data.shape[1]
    num_dims = len(data.shape) - 2

    data_vars = {
        'shift': (('round', 'channel', 'dim'), np.zeros((num_rounds, num_channels, num_dims))),
        'error': (('round', 'channel'), np.zeros((num_rounds, num_channels))),
        'diffphase': (('round', 'channel'), np.zeros((num_rounds, num_channels)))
    }
    coords = {'round': range(num_rounds), 'channel': range(num_channels), 'dim': range(num_dims)}
    registration = xr.Dataset(data_vars=data_vars, coords=coords)

    data_shifted = np.empty_like(data)

    for chn in range(num_channels):
        data_fft_base = fft.fftn(data[rnd_base][chn])
        for rnd in range(num_rounds):
            if rnd == rnd_base:
                reg_shift, error, diffphase = np.zeros(3), np.nan, np.nan
                data_shifted[rnd][chn] = data[rnd][chn]
            else:
                data_fft = fft.fftn(data[rnd][chn])
                reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                           data_fft,
                                                                           upsample_factor=upsample_factor,
                                                                           space='fourier')
                data_shifted[rnd][chn] = nd_shift(data[rnd][chn], reg_shift, cval=np.nan)
            loc = {'round': rnd, 'channel': chn}
            registration['shift'].loc[loc] = reg_shift  # pylint: disable=unsupported-assignment-operation
            registration['error'].loc[loc] = error  # pylint: disable=unsupported-assignment-operation
            registration['diffphase'].loc[loc] = diffphase  # pylint: disable=unsupported-assignment-operation

    return registration, data_shifted


def interchannel_registration(data_shifted, chn_base, upsample_factor):
    """Register all channels to `chn_base`.

    Parameters
    ----------
    data_shifted: array of shape (round, channel, z, y, x)
        Data to register, pre-corrected for round-to-round movement.
    chn_base: int
        Channel to register all other channels against
    upsample_factor: int
        controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns
    -------
    registration: xr.Dataset
        Contains the shifts, error, and phase difference calculated for each channel in input data
    """
    data_shifted = data_shifted.max(axis=0)

    num_channels = data_shifted.shape[0]
    num_dims = len(data_shifted.shape) - 1

    data_vars = {
        'shift': (('channel', 'dim'), np.zeros((num_channels, num_dims))),
        'error': (('channel'), np.zeros((num_channels))),
        'diffphase': (('channel'), np.zeros((num_channels)))
    }
    coords = {'channel': range(num_channels), 'dim': range(num_dims)}
    registration = xr.Dataset(data_vars=data_vars, coords=coords)

    # TODO: Is it possible to do all alignment in FFT space and re-use FFT results from chn_reg?
    data_fft_base = fft.fftn(data_shifted[chn_base])
    for chn in range(num_channels):
        if chn == chn_base:
            reg_shift, error, diffphase = np.zeros(3), np.nan, np.nan
        else:
            data_fft = fft.fftn(data_shifted[chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=upsample_factor,
                                                                       space='fourier')
            loc = {'channel': chn}
            registration['shift'].loc[loc] = reg_shift  # pylint: disable=unsupported-assignment-operation
            registration['error'].loc[loc] = error  # pylint: disable=unsupported-assignment-operation
            registration['diffphase'].loc[loc] = diffphase  # pylint: disable=unsupported-assignment-operation
    return registration


def full_reg(ds_intra, ds_inter):
    """Calculate final shifts to initial data array.

    Parameters
    ----------
    dfs_intra: xr.Dataset
        Intra-channel shifts with index (rnd, chn) and columns reg_shift (3d array), error, and diffphase
    df_inter: xr.Dataset
        Inter-channel shifts with index (chn,) and columns reg_shift (3d array), error, and diffphase

    Returns
    -------
    shift_info : array of shape (nrounds, nchannels, 3, 5)
        Data about the shift for all (round, channel) combinations is indexed by dimensinos 5 (size 3) and 6 (size 5):
            5 params: Intra-channel ed shift vector, RMS error, and diffphase
            5 params: Intra-round 3d shift vector, RMS error, and diffphase
            5 params: Total 3d shift vector, NaN, and NaN
    """
    shape = (len(ds_intra['round']), len(ds_intra['channel']), 3, 5)
    shift_info = np.full(shape, np.nan, dtype=np.float32)

    shift_info[..., 0, :3] = ds_intra['shift']
    shift_info[..., 0, 3] = ds_intra['error']
    shift_info[..., 0, 4] = ds_intra['diffphase']

    shift_info[..., 1, :3] = ds_inter['shift']
    shift_info[..., 1, 3] = ds_inter['error']
    shift_info[..., 1, 4] = ds_inter['diffphase']

    shift_info[..., 2, :3] = ds_intra['shift'] + ds_inter['shift']
    shift_info[..., 2, 3] = ds_intra['error'] + ds_inter['error']
    shift_info[..., 2, 4] = ds_intra['diffphase'] + ds_inter['diffphase']

    return shift_info


def smooth_shifts(shifts, smooth):
    chunks = {'round': 1, 'channel': 1, 'z_chunk': -1, 'y_chunk': -1, 'x_chunk': -1, 'kind': 1, 'shift': 1}
    result = shifts.chunk(chunks).map_blocks(spline_smooth, kwargs={'smooth': smooth})
    result.attrs['smooth'] = smooth
    return result


def spline_smooth(chunk, smooth):
    # Until templates are allowed in map_blocks, use this hack.
    # https://github.com/pydata/xarray/pull/3816
    if sum(chunk.shape) == 0:
        return chunk
    chunk_np = chunk.data
    orig_shape = chunk_np.shape
    chunk_np = chunk_np.squeeze()
    assert chunk_np.ndim == 2
    pnts = [chunk.coords['y_chunk'], chunk.coords['x_chunk']]
    result = csaps.csaps(pnts, chunk_np, pnts, smooth=smooth)
    result = result.reshape(orig_shape)
    return xr.DataArray(result, coords=chunk.coords, attrs=chunk.attrs, name=chunk.name)


def apply_shifts(data, shifts, depth_xy, depth_z):
    """Apply shifts to each (round, channel) combination of the data.

    Parameters
    ----------
    data: xarray.DataArray of shape (rounds, channels, z, y, x)
    shifts: nd.array of shape (rounds, channels, z_chunks, y_chunks, x_chunks, 3, 5)
        Data about the shift for all (round, channel) combinations
            5 params: Intra-channel shift vector, RMS error, and diffphase
            5 params: Intra-round shift vector, RMS error, and diffphase
            5 params: Total shift vector, RMS error, and NaN
    depth_xy : int
        Number of pixels each parallel chunk should share with its xy neighbors when applying shifts.
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.

    Returns
    -------
    xarray.DataArray with same shape as `data`
    """
    # Rechunk round/channel to be single-element chunks, so that we can efficiently distribute the
    # shift procedure.
    data = data.chunk({'round': 1, 'channel': 1})
    shifts = shifts.chunk({'round': 1, 'channel': 1, 'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'kind': -1, 'shift': -1})

    depth = (0, 0, depth_z, depth_xy, depth_xy)
    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')

    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so we can just squeeze out the extra dimensions.
    result = utils.blockwise_overlap(apply_shift_chunk,
                                     'rczyx',
                                     data.data,
                                     'rczyx',
                                     shifts.data,
                                     'rczyxmn',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


def apply_shift_chunk(data, shift):
    """Apply zyx shift to data, for use within blockwise context."""
    # Arrays are passed in with round and channel dimensions with length 1.  We remove those dimensions
    # and then add them back at the end.

    shift = shift.squeeze()
    shift = shift[2, :3]  # 2 is the full shift, and the first 3 elements are the shift vector
    if np.isnan(shift).all():
        return data

    orig_shape = data.shape
    data = data.squeeze()

    result = nd_shift(data, shift, cval=np.nan)
    return result.reshape(orig_shape)


def nd_shift(img, shift, cval=0):
    """Simple integer pixel shifter."""
    # ndimage sub-pixel registration is super duper slow.
    # return ndimage.shift(img, shift, cval=cval)
    shift = np.round(shift).astype(np.int)
    result = np.roll(img, shift, axis=(0, 1, 2))
    shift_z = shift[0]
    if shift_z > 0:
        result[:shift_z] = cval
    elif shift_z < 0:
        result[shift_z:] = cval

    shift_y = shift[1]
    if shift_y > 0:
        result[:, :shift_y] = cval
    elif shift_y < 0:
        result[:, shift_y:] = cval

    shift_x = shift[2]
    if shift_x > 0:
        result[:, :, :shift_x] = cval
    elif shift_x < 0:
        result[:, :, shift_x:] = cval

    return result
