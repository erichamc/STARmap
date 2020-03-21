"""Registration library."""
import logging

# import cupy.fft
# from scipy import fft
from numpy import fft

import dask.array as da
import numpy as np
import pandas as pd
from skimage import feature


def registration_fft(arr):
    #return cupy.fft.fftn(cupy.asarray(arr)).get()
    return fft.fftn(arr)


def myshift(img, shift):
    shift = np.round(shift).astype(np.int)
    result = np.roll(img, shift, axis=(0, 1, 2))
    shift_z = shift[0]
    if shift_z > 0:
        result[:shift_z] = 0
    elif shift_z < 0:
        result[shift_z:] = 0

    shift_y = shift[1]
    if shift_y > 0:
        result[:, :shift_y] = 0
    elif shift_y < 0:
        result[:, shift_y:] = 0

    shift_x = shift[2]
    if shift_x > 0:
        result[:, :, :shift_x] = 0
    elif shift_x < 0:
        result[:, :, shift_x:] = 0

    return result


def register(data, rounds, rnd_base, chn_base, xy_depth, upsample_factor=1):
    # Below, the data will be stacked together, so all round information can be lost. (TODO: Use xarray)
    # Rounds do not need to be in a specific order, so we need to lookup the round in our list.
    rounds = list(rounds)
    rnd_base = rounds.index(rnd_base)

    # Each round is a slightly different size, depending on how well the microscrope was
    # aligned and how each round was stitched.  First thing is to stack data across rounds,
    # trimming to make each round the same shape.
    shape_min = np.min([data[rnd].shape[1:] for rnd in rounds], axis=0)
    slices = (slice(None), slice(shape_min[0]), slice(shape_min[1]), slice(shape_min[2]))
    data_stack = da.stack([data[rnd][slices] for rnd in rounds])
    data_reg_stack = data_stack.map_overlap(register_chunk,
                                            depth=(0, 0, 0, xy_depth, xy_depth),
                                            dtype=data_stack.dtype,
                                            rnd_base=rnd_base,
                                            chn_base=chn_base,
                                            upsample_factor=upsample_factor)

    # Put the data back into dictionary form, using the round numbers/ordering passed in.
    return {rnd: data_reg_rnd for rnd, data_reg_rnd in zip(rounds, data_reg_stack)}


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

    df_chn, data_chn_shifted = chn_reg(chunk, rnd_base, upsample_factor)
    df_rnd = rnd_reg(data_chn_shifted, chn_base, upsample_factor)
    return full_reg(chunk, df_chn, df_rnd)


def chn_reg(data, rnd_base, upsample_factor):
    """Register all the rounds to round rnd_base, calculating each channel independently."""
    data_list = []
    data_shifted = np.empty_like(data)
    data_shifted[rnd_base] = data[rnd_base]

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
            data_shifted[rnd][chn] = myshift(data[rnd][chn], reg_shift)
            data_list.append((rnd, chn, reg_shift, error, diffphase))
    frame = pd.DataFrame(data_list, columns=['rnd', 'chn', 'reg_shift', 'error', 'diffphase'])
    data_shifted = data_shifted.sum(axis=0)
    return frame.set_index(['rnd', 'chn']), data_shifted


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
    - data: array of (round, channel, z, y, x)
    - df_chn: dataframe with index (round, channel) containing 3-d translations in `reg_shift`
      column of shape (3,)
    - df_rnd: dataframe with index (round,) containing 3-d translations in `reg_shift`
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
                data_full[rnd][chn] = myshift(data[rnd][chn], shift)
            else:
                data_full[rnd][chn] = data[rnd][chn]
    return data_full
