"""Registration library."""
from collections.abc import Iterable
import numpy as np
import pandas as pd
import xarray as xr
# TODO: Use scipy.fft or cupy.fft?
from numpy import fft
from skimage import feature
import xarray as xr

from starmap2 import utils

# TODO: Smooth shifts across spatial extend of sample
# TODO: Determine depth automatically from shift sizes


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def register(data, rounds, channels, rnd_base, chn_base, depth_xy, depth_z=0, upsample_factor=1):
    """Apply dot-based registration to multiple datasets.  Shifts are determined from first item in dataset.

    See `calculate_shifts` and `apply_shifts` for details about registration.

    Parameters
    ----------
    data : xarray.DataArray or list of xarray.DataArray of shape (rounds, channels, z, y, x)
        Data arrays to be registered using dots.  Shifts are calculated using first element of list.
    rounds : iterable of int
        Rounds to use for detection of dots
    channels : iterable of int, optional
        Channels to use for detection of dots
    rnd_base : int
        Round to register all other rounds against
    chn_base :
        Channel to register all other channels against
    depth_xy : int
        Number of pixels each parallel block should share with its neighbors when applying shifts.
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
        data_list = [data]
    else:
        data_list = list(data)

    data_slices = [d.sel(round=rounds, channel=channels) for d in data_list]
    rnd_base_after_sel = list(rounds).index(rnd_base)
    chn_base_after_sel = list(channels).index(chn_base)

    shifts = calculate_shifts(data_slices[0],
                              rnd_base=rnd_base_after_sel,
                              chn_base=chn_base_after_sel,
                              upsample_factor=upsample_factor)

    data_registered = []
    for data_slice, data_orig in zip(data_slices, data_list):
        shifted = apply_shifts(data_slice, shifts, depth_xy, depth_z)
        data_final = shifted.combine_first(data_orig)  # Wrap back in the data tha was not part of the registration.
        data_registered.append(data_final)

    if len(data_registered) == 1:
        data_registered = data_registered[0]
    return {'registered': data_registered, 'shifts': shifts}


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
    # Rechunk data so that all rounds and channels for a region are calculated together.
    data = data.chunk({'round': -1, 'channel': -1})

    # TODO: Figure out how to drop'.data' and use xarray version.  Be careful of using chn_base/rnd_base after selection
    #       removes some rounds/channels.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    return data.data.map_blocks(calculate_shifts_chunk,
                                dtype=data.dtype,
                                chunks=(data.shape[0], data.shape[1], 1, 1, 1, 3, 5),
                                new_axis=(5, 6),
                                rnd_base=rnd_base,
                                chn_base=chn_base,
                                upsample_factor=upsample_factor)


def calculate_shifts_chunk(chunk, rnd_base, chn_base, upsample_factor):
    """Calculate registration shifts for a single chunk.  See `calculate_shifts` for details."""
    # TODO: equalize?
    if chunk.ndim != 5:
        raise ValueError('Registration works on 5-d chunks (round, channel, z, y, x), but shape given is %s' %
                         chunk.shape)

    df_chn, data_chn_shifted, shift_limits = intrachannel_registration(chunk, rnd_base, upsample_factor)

    # Slice data edges with nan's that were shifted in during intrachannel registration.
    # Round limits to integers, rounding away from zero.
    shift_limits = (np.sign(shift_limits) * np.ceil(np.abs(shift_limits))).astype(np.int)
    slice_z = slice(shift_limits[0, 0], data_chn_shifted.shape[2] + shift_limits[1, 0])  # pylint: disable=unsubscriptable-object
    slice_y = slice(shift_limits[0, 1], data_chn_shifted.shape[3] + shift_limits[1, 1])  # pylint: disable=unsubscriptable-object
    slice_x = slice(shift_limits[0, 2], data_chn_shifted.shape[4] + shift_limits[1, 2])  # pylint: disable=unsubscriptable-object
    data_chn_shifted = data_chn_shifted[:, :, slice_z, slice_y, slice_x]
    num_nan = np.count_nonzero(np.isnan(data_chn_shifted))
    if num_nan:
        raise RegistrationError('Algorithm error: Shifted edges has failed.')

    # Max project across rounds.
    data_chn_shifted = data_chn_shifted.max(axis=0)

    df_rnd = interchannel_registration(data_chn_shifted, chn_base, upsample_factor)
    return full_reg(chunk, df_chn, df_rnd)


def intrachannel_registration(data, rnd_base, upsample_factor):
    """Register all the rounds to round rnd_base, calculating each channel independently.

    Args:
        data: numpy.array of shape (rounds, channels, z, y, x)
        rnd_base: index of round to use as base to register all other rounds against
        upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns:
        nd.array like `data` containing intra-channel registered data
        nd.array of shape (2, 3) containing shifts across this sample as the (max, min) limits in (z, y, x)
    """
    data_list = []
    data_shifted = np.empty_like(data)
    data_shifted[rnd_base] = data[rnd_base]

    shift_limits = np.zeros((2, 3))

    for chn in range(data.shape[1]):
        data_fft_base = fft.fftn(data[rnd_base][chn])
        for rnd in range(data.shape[0]):
            if rnd == rnd_base:
                continue
            data_fft = fft.fftn(data[rnd][chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=upsample_factor,
                                                                       space='fourier')
            data_shifted[rnd][chn] = nd_shift(data[rnd][chn], reg_shift, cval=np.nan)
            data_list.append((rnd, chn, reg_shift, error, diffphase))
            shift_limits[0] = np.max([reg_shift, shift_limits[0]], axis=0)
            shift_limits[1] = np.min([reg_shift, shift_limits[1]], axis=0)
    frame = pd.DataFrame(data_list, columns=['rnd', 'chn', 'reg_shift', 'error', 'diffphase'])
    return frame.set_index(['rnd', 'chn']), data_shifted, shift_limits


def interchannel_registration(data_shifted, chn_base, upsample_factor):
    """Register all channels to `chn_base`.

    Parameters
    ----------
    data_shifted: array of shape (channel, z, y, x)
        Data to register, pre-corrected for round-to-round movement.
    chn_base :
        Channel to register all other channels against
    upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns
    -------
    shifts : pandas.DataFrame
        Results of translation for each channel with columns:
            chn: int
               channel being registered against `chn_base`
            reg_shift: array of size 3
               Shift vector to register the images
            error: float
               Translation invariant normalized RMS error between the images
            diffphase:
                Global phase difference between the images
    """
    data_list = []
    # TODO: Is it possible to do all alignment in FFT space and re-use FFT results from chn_reg?
    data_fft_base = fft.fftn(data_shifted[chn_base])
    for chn in range(data_shifted.shape[0]):
        if chn != chn_base:
            data_fft = fft.fftn(data_shifted[chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=upsample_factor,
                                                                       space='fourier')
            data_list.append((chn, reg_shift, error, diffphase))
    frame = pd.DataFrame(data_list, columns=['chn', 'reg_shift', 'error', 'diffphase'])
    return frame.set_index(['chn'])


# TODO: Have this return a xr.Dataset or a pd.DataFrame
def full_reg(data, df_chn, df_rnd):
    """Calculate final shifts to initial data array.

    Parameters
    ----------
        data: array of (round, channel, z, y, x)
        df_chn: dataframe with index (round, channel) containing 3-d translations in `reg_shift`
        column of shape (3,)
        df_rnd: dataframe with index (round,) containing 3-d translations in `reg_shift`
        column of shape (3,)

    Returns
    -------
    shift_info : array of shape (nrounds, nchannels, 3, 5)
        Data about the shift for all (round, channel) combinations
            5 params: Intra-channel shift vector, RMS error, and diffphase
            5 params: Intra-round shift vector, RMS error, and diffphase
            5 params: Total shift vector, RMS error, and NaN
    """
    shift_shape = (data.shape[0], data.shape[1], 3, 5)
    shifts = np.full(shift_shape, np.nan, dtype=np.float32)

    for chn in range(data.shape[1]):
        shift_rnd = df_rnd.loc[chn] if chn in df_rnd.index else None

        for rnd in range(data.shape[0]):
            shift_chn = df_chn.loc[rnd, chn] if (rnd, chn) in df_chn.index else None

            if shift_chn is not None or shift_rnd is not None:
                shift = np.zeros(3)
                variance = 0
                if shift_chn is not None:
                    shift += shift_chn.reg_shift
                    shifts[rnd, chn, 0, :3] = shift_chn.reg_shift
                    shifts[rnd, chn, 0, 3] = shift_chn.error
                    shifts[rnd, chn, 0, 4] = shift_chn.diffphase
                    variance = shift_chn.error * shift_chn.error
                if shift_rnd is not None:
                    shift += shift_rnd.reg_shift
                    shifts[rnd, chn, 1, :3] = shift_rnd.reg_shift
                    shifts[rnd, chn, 1, 3] = shift_rnd.error
                    shifts[rnd, chn, 1, 4] = shift_rnd.diffphase
                    variance = shift_rnd.error * shift_rnd.error
                shifts[rnd, chn, 2, :3] = shift
                shifts[rnd, chn, 2, 4] = np.sqrt(variance)
    return shifts[:, :, None, None, None, :, :]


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
    shifts = shifts.rechunk({0: 1, 1: 1})  # TODO: Switch to xarray so we can use names here

    depth = (0, 0, depth_z, depth_xy, depth_xy)
    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    result = utils.blockwise_overlap(apply_shift_chunk,
                                     'rczyx',
                                     data.data,
                                     'rczyx',
                                     shifts,
                                     'rczyxmn',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True)
    return xr.DataArray(result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)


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
