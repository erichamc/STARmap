"""Registration library."""
import numpy as np
import pandas as pd
# TODO: Use scipy.fft or cupy.fft?
from numpy import fft
from skimage import feature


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


def register(data, rnd_base, chn_base, xy_depth, upsample_factor=1):
    data = data.rechunk({0: -1, 1: -1})
    return data.map_overlap(register_chunk,
                            depth=(0, 0, 0, xy_depth, xy_depth),
                            dtype=data.dtype,
                            rnd_base=rnd_base,
                            chn_base=chn_base,
                            upsample_factor=upsample_factor)


def register_chunk(chunk, rnd_base, chn_base, upsample_factor):
    """Perform full registration across rounds, and then across channels.

    - Initial image preprocessing
    - Registers subequent rounds to round rnd_base, separately for each channel
    - Sums within channel, and registers channels to channel chn_base

    Args:
        chunk: array of shape (rounds, channels, z, y, x)
        rnd_base: index of round to use as base to register all other rounds against
        chn_base: index of channel to use as base to register all other channels against
        upsample_factor: controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns:
        Fully registered data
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
    """Apply final calculated shifts to initial data array.

    Args:
        data: array of (round, channel, z, y, x)
        df_chn: dataframe with index (round, channel) containing 3-d translations in `reg_shift`
        column of shape (3,)
        df_rnd: dataframe with index (round,) containing 3-d translations in `reg_shift`
        column of shape (3,)
    """
    data_full = np.empty_like(data)
    for chn in range(data.shape[1]):
        shift_rnd = df_rnd.loc[chn].reg_shift if chn in df_rnd.index else None
        for rnd in range(data.shape[0]):
            shift_chn = df_chn.loc[rnd, chn].reg_shift if (rnd, chn) in df_chn.index else None
            if shift_chn is not None or shift_rnd is not None:
                shift = np.array([0., 0., 0.])
                if shift_chn is not None:
                    shift += shift_chn
                if shift_rnd is not None:
                    shift += shift_rnd
                print('Shifting %s %s %s' % (rnd, chn, shift))
                data_full[rnd][chn] = nd_shift(data[rnd][chn], shift, cval=np.nan)
            else:
                data_full[rnd][chn] = data[rnd][chn]
    return data_full
