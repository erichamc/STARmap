"""Registration library."""
import numpy as np
import pandas as pd
# TODO: Use scipy.fft or cupy.fft?
from numpy import fft
from skimage import feature
import xarray as xr

from starmap2 import utils


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def registration_fft(arr):
    #return cupy.fft.fftn(cupy.asarray(arr)).get()
    return fft.fftn(arr)


def nd_shift(img, shift, cval=0):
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


def register_full_multiple(data_list, rounds, channels, rnd_base, chn_base, xy_depth, upsample_factor=1):
    data_sliced_list = [d.sel(round=rounds, channel=channels) for d in data_list]

    shifts = shifts_full(data_sliced_list[0], rnd_base=rnd_base, chn_base=chn_base, upsample_factor=upsample_factor)

    data_out = []
    for data_sliced, data_all in zip(data_sliced_list, data_list):
        data_sliced_shifted = apply_shift_full(data_sliced, shifts, xy_depth)
        data_final = data_sliced_shifted.combine_first(data_all)
        data_out.append(data_final)
    return {'registered': data_out, 'shifts': shifts}


def register_full(data, rnd_base, chn_base, xy_depth, upsample_factor=1):
    """Perform full registration across rounds, and then across channels.

    Two shifts are applied:
        - Intra-channel: Register rounds to round rnd_base
        - Intra-round: Sums channels within round and registers channels to channel chn_base

    Args:
        data: xarray.DataArray of shape (rounds, channels, z, y, x)
        rnd_base: index of round to use as base to register all other rounds against
        chn_base: index of channel to use as base to register all other channels against
        xy_depth: additional border to add to parallel chunks when applying shift.  Should be larger
                  than an expected shift, so that empty pixels are not shifted in.
        upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns:
        xarray.DataArray with same shape as `data`
    """
    shifts = shifts_full(data, rnd_base, chn_base, upsample_factor)
    # TODO: Smooth shifts across sample
    # TODO: If a large shift is found, increase depth during apply_shift
    data_registered = apply_shift_full(data, shifts, xy_depth)
    return data_registered


def shifts_full(data, rnd_base, chn_base, upsample_factor=1):
    """Calculate shifts for each (round, channel) relative to the base round and channel.

    Two shifts are applied:
        - Intra-channel: Register rounds to round rnd_base
        - Intra-round: Sums channels within round and registers channels to channel chn_base

    Args:
        data: xarray.DataArray of shape (rounds, channels, z, y, x)
        rnd_base: index of round to use as base to register all other rounds against
        chn_base: index of channel to use as base to register all other channels against
        upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns:
        xarray.DataArray chunked the same as data, with each "chunk" containing an array of shifts with
        shape (rounds, channels, 13), where the 13 parameters are
          5: intra-channel shift (3d shift, error, diffphase)
          5: intra-round shift (3d shift, error, diffphase)
          3: final shift
    """
    # Rechunk data so that all rounds and channels for a region are calculated together.
    data = data.chunk({'round': -1, 'channel': -1})

    # TODO: Switch from the dask map_blocks to the xarray version.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    result = data.data.map_blocks(shifts_chunk,
                                  dtype=data.dtype,
                                  chunks=(data.shape[0], data.shape[1], 13),
                                  drop_axis=(3, 4),
                                  rnd_base=rnd_base,
                                  chn_base=chn_base,
                                  upsample_factor=upsample_factor)
    return result


def apply_shift_full(data, shifts, xy_depth):
    """Apply shifts to each (round, channel) combination of the data.

    Args:
        data: xarray.DataArray of shape (rounds, channels, z, y, x)
        shifts: nd.array of shifts for the chunk of shape (round, channel, 13 parameters)
            5: intra-channel shift (3d shift, error, diffphase)
            5: intra-round shift (3d shift, error, diffphase)
            3: final shift
        xy_depth: additional border to add to parallel chunks when applying shift.  Should be larger
                  than an expected shift, so that empty pixels are not shifted in.

    Returns:
        xarray.DataArray with same shape as `data`
    """
    # Rechunk data and shifts so that each (round, channel) is handled independently.
    data = data.chunk({'round': 1, 'channel': 1})  # zyx chunking remains the same
    shifts = shifts[:, :, :].rechunk((1, 1, -1))
    depth = (0, 0, 0, xy_depth, xy_depth)
    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    result = utils.blockwise_overlap(apply_shift_chunk,
                                     'rczyx',
                                     data.data,
                                     'rczyx',
                                     shifts,
                                     'rcs',
                                     depth=depth,
                                     dtype=data.dtype)
    return xr.DataArray(result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)


def shifts_chunk(chunk, rnd_base, chn_base, upsample_factor):
    """Perform full registration across rounds, and then across channels.

    - Intra-channel: Register rounds to round rnd_base
    - Intra-round: Sums channels within round (each dot shows up in one round), and registers channels to channel chn_base

    Args:
        chunk: nd.array of shape (rounds, channels, z, y, x)
        rnd_base: index of round to use as base to register all other rounds against
        chn_base: index of channel to use as base to register all other channels against
        upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns:
        nd.array of shifts for the chunk of shape (round, channel, 13 parameters)
          5: intra-channel shift (3d shift, error, diffphase)
          5: intra-round shift (3d shift, error, diffphase)
          3: final shift
    """
    # TODO: equalize?
    if chunk.ndim != 5:
        raise ValueError('Registration works on 5-d chunks (round, channel, z, y, x), but shape given is %s' %
                         chunk.shape)

    df_chn, data_chn_shifted, shift_limits = chn_reg(chunk, rnd_base, upsample_factor)

    # Round limits to integers, rounding away from zero.
    shift_limits = (np.sign(shift_limits) * np.ceil(np.abs(shift_limits))).astype(np.int)

    slice_z = slice(shift_limits[0, 0], data_chn_shifted.shape[2] + shift_limits[1, 0])  # pylint: disable=unsubscriptable-object
    slice_y = slice(shift_limits[0, 1], data_chn_shifted.shape[3] + shift_limits[1, 1])  # pylint: disable=unsubscriptable-object
    slice_x = slice(shift_limits[0, 2], data_chn_shifted.shape[4] + shift_limits[1, 2])  # pylint: disable=unsubscriptable-object
    data_chn_shifted = data_chn_shifted[:, :, slice_z, slice_y, slice_x]

    num_nan = np.count_nonzero(np.isnan(data_chn_shifted))
    if num_nan:
        raise RegistrationError('Algorithm error: Shifted edges has failed.')

    data_chn_shifted = data_chn_shifted.max(axis=0)

    df_rnd = rnd_reg(data_chn_shifted, chn_base, upsample_factor)
    return full_reg(chunk, df_chn, df_rnd)


def chn_reg(data, rnd_base, upsample_factor):
    """Register all the rounds to round rnd_base, calculating each channel independently."""
    data_list = []
    data_shifted = np.empty_like(data)
    data_shifted[rnd_base] = data[rnd_base]

    shift_limits = np.zeros((2, 3))

    for chn in range(data.shape[1]):
        data_fft_base = registration_fft(data[rnd_base][chn])
        for rnd in range(data.shape[0]):
            if rnd == rnd_base:
                continue
            data_fft = registration_fft(data[rnd][chn])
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


def rnd_reg(data_shifted, chn_base, upsample_factor):
    """Register all channels to `chn_base`.

    Args:
        data_shifted: array of shape (channel, z, y, x), pre-corrected for round-to-round movement.
        chn_base: index of channel to use as base to register all other channels against
    """
    data_list = []
    # TODO: Is it possible to do all alignment in FFT space and re-use FFT results from chn_reg?
    data_fft_base = registration_fft(data_shifted[chn_base])
    for chn in range(data_shifted.shape[0]):
        if chn != chn_base:
            data_fft = registration_fft(data_shifted[chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=upsample_factor,
                                                                       space='fourier')
            data_list.append((chn, reg_shift, error, diffphase))
    frame = pd.DataFrame(data_list, columns=['chn', 'reg_shift', 'error', 'diffphase'])
    return frame.set_index(['chn'])


def full_reg(data, df_chn, df_rnd):
    """Calculate final shifts to initial data array.

    Args:
        data: array of (round, channel, z, y, x)
        df_chn: dataframe with index (round, channel) containing 3-d translations in `reg_shift`
        column of shape (3,)
        df_rnd: dataframe with index (round,) containing 3-d translations in `reg_shift`
        column of shape (3,)

    Returns:
        nd.array of shifts for the chunk of shape (round, channel, 13 parameters)
          5: intra-channel shift (3d shift, error, diffphase)
          5: intra-round shift (3d shift, error, diffphase)
          3: final shift
    """
    shift_shape = (data.shape[0], data.shape[1], 13)
    shifts = np.full(shift_shape, np.nan, dtype=np.float32)

    for chn in range(data.shape[1]):
        shift_rnd = df_rnd.loc[chn] if chn in df_rnd.index else None

        for rnd in range(data.shape[0]):
            shift_chn = df_chn.loc[rnd, chn] if (rnd, chn) in df_chn.index else None

            if shift_chn is not None or shift_rnd is not None:
                shift = np.zeros(3)
                if shift_chn is not None:
                    shift += shift_chn.reg_shift
                    shifts[rnd, chn, 0:3] = shift_chn.reg_shift
                    shifts[rnd, chn, 3] = shift_chn.error
                    shifts[rnd, chn, 4] = shift_chn.diffphase
                if shift_rnd is not None:
                    shift += shift_rnd.reg_shift
                    shifts[rnd, chn, 5:8] = shift_rnd.reg_shift
                    shifts[rnd, chn, 8] = shift_rnd.error
                    shifts[rnd, chn, 9] = shift_rnd.diffphase
                print('Shifting %s %s %s' % (rnd, chn, shift))
                shifts[rnd, chn, 10:13] = shift
    return shifts


def apply_shift_chunk(data, shift):
    assert isinstance(data, np.ndarray)
    assert isinstance(shift, list)
    assert len(shift) == 1

    shift = shift[0]
    shift = shift.squeeze()
    shift = shift[10:13]  # Final 3 slots are full shift
    if np.isnan(shift).all():
        return data

    orig_shape = data.shape
    data = data.squeeze()
    result = nd_shift(data, shift, cval=np.nan)
    return result.reshape(orig_shape)
