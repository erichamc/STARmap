"""Methods for registering dots across multiple rounds and channels."""

import csaps
import numpy as np
import xarray as xr
# TODO: Use scipy.fft or cupy.fft?
from numpy import fft
from skimage import registration

from starmap2 import utils
from starmap2 import registration_utils

# TODO: Determine depth automatically from shift sizes


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def register(data, rnd_base, chn_base, depth_xy, depth_z, shift_smooth=None, upsample_factor=1):
    """Apply dot-based registration to one or more datasets.

    If multiple datasets are given, shifts are determined using first item in dataset and then applied
    to all datasets.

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
    depth_z : int
        Number of pixels each parallel chunk should share with its z neighbors when applying shifts.
    shift_smooth: float (between 0 and 1)
        Smoothing parameter for spline fit of spatial distribution of tile shift offsets.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    registration_info : dict
        Dictionary with two string keys:
            'registered': xarray.DataArray with same shape as `data`
            'shifts_orig': array - see `calculate_shifts` for details on its contents
            'shifts_smooth': array - shifts after smoothing spatially across dataset
    """
    if isinstance(data, xr.DataArray):
        data = [data]
    else:
        data = list(data)

    shifts_orig = calculate_shifts(data[0], rnd_base=rnd_base, chn_base=chn_base, upsample_factor=upsample_factor)

    if shift_smooth:
        shifts_smoothed = smooth_shifts(shifts_orig, shift_smooth)
    else:
        shifts_smoothed = shifts_orig

    # Select the final, full shifts (dropping the intra- and inter-channel shifts).
    # Select the 3-d vector of shifts (dropping the error and diffphase).
    shifts = shifts_smoothed.sel(kind=2, shift=[0, 1, 2])

    data_registered = []
    for arr in data:
        shifted = apply_shifts(arr, shifts, depth_xy, depth_z)
        data_registered.append(shifted)

    if len(data_registered) == 1:
        data_registered = data_registered[0]
    return {'registered': data_registered, 'shifts_orig': shifts_orig, 'shifts_smooth': shifts_smoothed}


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
    shift_info : array chunked like `data`, carrying data with shape (3, 5):
        3: kinds of shift: intra-channel, inter-channel, and final
        5: shift calculation (3d shift, error, diffphase)
    """
    # Rechunk data so that all rounds and channels for a region are chunked together.
    data = data.chunk({'round': -1, 'channel': -1})

    # Need dask since xarray.map_blocks does not support changing chunks or axes.
    # Verify dimension ordering before dropping out of xarray into dask.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    shifts = data.data.map_blocks(calculate_shifts_chunk,
                                  dtype=data.dtype,
                                  chunks=(data.shape[0], data.shape[1], 1, 1, 1, 3, 5),
                                  new_axis=(5, 6),
                                  rnd_base=rnd_base,
                                  chn_base=chn_base,
                                  upsample_factor=upsample_factor)
    # TODO: Use round, channel coordinates (from original array)
    # TODO: Create descriptive coordinates for kind and shift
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

    # Add  the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(shift_info, (2, 3, 4))  # shape = (nrounds, nchannels, 1, 1, 1, 3, 5)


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
    registered: xr.Dataset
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
    registered = xr.Dataset(data_vars=data_vars, coords=coords)

    data_shifted = np.empty_like(data)

    for chn in range(num_channels):
        data_fft_base = fft.fftn(data[rnd_base][chn])
        for rnd in range(num_rounds):
            if rnd == rnd_base:
                reg_shift, error, diffphase = np.zeros(3), np.nan, np.nan
                data_shifted[rnd][chn] = data[rnd][chn]
            else:
                data_fft = fft.fftn(data[rnd][chn])
                reg_shift, error, diffphase = registration.phase_cross_correlation(data_fft_base,
                                                                                   data_fft,
                                                                                   upsample_factor=upsample_factor,
                                                                                   space='fourier')
                data_shifted[rnd][chn] = registration_utils.nd_shift(data[rnd][chn], reg_shift, cval=np.nan)
            loc = {'round': rnd, 'channel': chn}
            registered['shift'].loc[loc] = reg_shift  # pylint: disable=unsupported-assignment-operation
            registered['error'].loc[loc] = error  # pylint: disable=unsupported-assignment-operation
            registered['diffphase'].loc[loc] = diffphase  # pylint: disable=unsupported-assignment-operation

    return registered, data_shifted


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
    registered: xr.Dataset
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
    registered = xr.Dataset(data_vars=data_vars, coords=coords)

    # TODO: Is it possible to do all alignment in FFT space and re-use FFT results from chn_reg?
    data_fft_base = fft.fftn(data_shifted[chn_base])
    for chn in range(num_channels):
        if chn == chn_base:
            reg_shift, error, diffphase = np.zeros(3), np.nan, np.nan
        else:
            data_fft = fft.fftn(data_shifted[chn])
            reg_shift, error, diffphase = registration.phase_cross_correlation(data_fft_base,
                                                                               data_fft,
                                                                               upsample_factor=upsample_factor,
                                                                               space='fourier')
            loc = {'channel': chn}
            registered['shift'].loc[loc] = reg_shift  # pylint: disable=unsupported-assignment-operation
            registered['error'].loc[loc] = error  # pylint: disable=unsupported-assignment-operation
            registered['diffphase'].loc[loc] = diffphase  # pylint: disable=unsupported-assignment-operation
    return registered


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
    """Apply chunked shifts to each (round, channel) combination of the data.

    Parameters
    ----------
    data: xarray.DataArray of shape (rounds, channels, z, y, x)
    shifts: nd.array of shape (rounds, channels, z_chunks, y_chunks, x_chunks, 3)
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
    shifts = shifts.chunk({'round': 1, 'channel': 1, 'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'shift': -1})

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
    result = utils.blockwise_overlap(registration_utils.apply_shift_chunk,
                                     'rczyx',
                                     data.data,
                                     'rczyx',
                                     shifts.data,
                                     'rczyxs',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)
