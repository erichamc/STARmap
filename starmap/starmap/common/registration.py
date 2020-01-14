"""Methods for registration of STARmap FOVs, both across rounds and across channels."""
import logging
import math

import cupy
import dask.array as da
import numpy as np
from numpy import fft  # from scipy import fft
import pandas as pd
from scipy import ndimage
from skimage import exposure
from skimage import feature

# TODO: Only enable this if no interference with GPU-based deconvolultion (does TF release the GPU memory?)
# TODO: Make this auto-detected
# TODO: Try using cupyx.scipy.ndimage.shift, once it supports spline orders greater than 1
HAS_GPU = False


def best_fft(arr):
    if HAS_GPU:
        return cupy.fft.fftn(cupy.asarray(arr)).get()
    else:
        return fft.fftn(arr)


class RegistrationError(Exception):
    pass


def register_volume_to_channel(base_channel_data, data, channel, params):
    logging.info('Starting registration')

    method = params['registration_method']
    if method != 'fft_translation':
        raise RegistrationError('Unknown registration method: %s' % method)

    upsample_factor = params['registration_upsample_factor']

    # For registration, data needs to be the same size. Crop to the minimum size in each dimension
    # between the two datasets.  Datasets are usually the same within a handful of pixels.
    min_shape = list(map(min, zip(data.shape[1:], base_channel_data.shape)))
    slices = tuple(slice(None, limit) for limit in min_shape)
    data_slices = (slice(channel, channel + 1), ) + slices  # Register just based on single channel

    logging.info('Cropping data.shape=%s and base_data.shape=%s to %s', data.shape[1:], base_channel_data.shape,
                 min_shape)
    reg_shift, error, diffphase = feature.register_translation(base_channel_data[slices],
                                                               data[data_slices].squeeze(),
                                                               upsample_factor=upsample_factor)

    # Final registration can use the original, unsliced view of the data.
    registered_data = shift_zyx(data, reg_shift)
    logging.info('Registration complete')
    return reg_shift, error, diffphase, registered_data


def shift_zyx(data, shift):
    """Shift each channel of the data using ndimage.shift."""
    logging.info('Shifting image by %s', shift)

    # Using dask array for parallel computation.
    arr = da.from_array(data, chunks=(1, 64, 512, 512))  # Chunks should be single-channel

    def _shift(chunk):
        """Shift a single chunk, first squeezing out the channel dimension."""
        if chunk.shape[0] != 1:
            raise RegistrationError('Chunks should be single-channel, but shape is: %s' % chunk.shape)
        chunk = np.squeeze(chunk, axis=0)
        chunk = ndimage.shift(chunk, shift)
        return np.expand_dims(chunk, axis=0)

    # Depth is the padding from neighboring chunks to add when doing overlapping calculations.
    def get_depth(value):
        if value < 0:
            return 0, math.ceil(abs(value))
        return math.ceil(value), 0

    # +1 is because shift is 3d, but our data is 4d because it includes channel
    depth = {i + 1: get_depth(v) for i, v in enumerate(shift)}

    # Boundary must be 'none' when using asymmetric depth.  Edge pixels shifted in will
    # be set to 0, including pixels interpolated from those shifted in.
    result = arr.map_overlap(_shift, depth=depth, boundary='none', dtype=arr.dtype)
    return result.compute()


def register(data, chn_base):
    """Perform full registration across rounds, and then across channels.

    - Initial image preprocessing
    - Registers subequent rounds to round 0, separately for each channel
    - Sums within channel, and registers channels to channel `chn_base`


    Args:
        data: array of shape (rounds, channels, z, y, x)
        chn_base: index of channel to use as base to register all other channels against

    Returns:
        Registration offsets per-channel and per-roudn, along with fully registered data
    """
    data_eq = equalize(data, chn_base)
    df_chn, data_chn_shifted = chn_reg(data_eq)
    df_rnd = rnd_reg(data_chn_shifted, chn_base)
    data_reg = full_reg(data_eq, df_chn, df_rnd)
    return df_chn, df_rnd, data_eq, data_reg


def register_list(data_list):
    """Using first image as a base, register subsequent data items using 3-d translations."""
    df_data = []
    data_fft_base = best_fft(data_list[0])
    for index in range(1, len(data_list)):
        data_fft = best_fft(data_list[index])
        reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                   data_fft,
                                                                   upsample_factor=10,
                                                                   space='fourier')
        df_data.append((index, reg_shift, error, diffphase))
    return pd.DataFrame(df_data, columns=['index', 'reg_shift', 'error', 'diffphase'])


def equalize(data, chn_base):
    """For each round, equalize every channel's histogram to the base channel's histogram."""
    logging.info('Equalizing histograms')

    result = np.empty(data.shape, dtype=data.dtype)
    for rnd in range(data.shape[0]):
        for chn in range(data.shape[1]):
            logging.info(' -- rnd=%d, chn=%d', rnd, chn)
            if chn == chn_base:
                result[rnd, chn] = data[rnd, chn]
            else:
                result[rnd, chn] = exposure.match_histograms(data[rnd, chn], data[rnd, chn_base])

    logging.info('Done equalizing histograms')
    return result


def equalize_parallel(data, chn_base, num_workers=1):
    """For each round, equalize every channel's histogram to the base channel's histogram."""
    logging.info('Equalizing histograms')

    # Parallel implementation, using dask arrays.
    def equalize_block(arr, block_id=None):
        chn = block_id[1]
        if chn == chn_base:
            return arr
        rnd = block_id[0]
        return exposure.match_histograms(arr, data[rnd:rnd + 1, chn_base:chn_base + 1])

    # Chunk data to round+channel granularity.
    chunks = [1, 1] + list(data.shape[2:])
    data_eq_da = da.from_array(data, chunks=chunks)

    # Map the computation over each of the chunks.

    result = data_eq_da.map_blocks(equalize_block, dtype=data.dtype)

    # Restrict workers so that memory does not blow up.
    result = result.compute(num_workers=num_workers)
    logging.info('Done equalizing histograms')
    return result


def chn_reg(data):
    """Register all the rounds to round 0, calculating each channel independently."""
    logging.info('Registering within channel')
    data_list = []
    data_shifted = np.zeros_like(data)
    data_shifted[0] = data[0]  # Register everything against round 0
    for chn in range(data.shape[1]):
        logging.info('Registering within channel %d', chn)
        data_fft_base = best_fft(data[0][chn])
        for rnd in range(1, data.shape[0]):
            data_fft = best_fft(data[rnd][chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=10,
                                                                       space='fourier')
            data_shifted[rnd][chn] = ndimage.shift(data[rnd][chn], reg_shift)
            data_list.append((rnd, chn, reg_shift, error, diffphase))
            logging.info('  Round %d shift: %s', rnd, reg_shift)
    frame = pd.DataFrame(data_list, columns=['rnd', 'chn', 'reg_shift', 'error', 'diffphase'])
    data_shifted = data_shifted.sum(axis=0)
    return frame.set_index(['rnd', 'chn']), data_shifted


def rnd_reg(data_shifted, chn_base):
    """Register all channels to `chn_base`.

    Args:
        data_shifted: array of shape (channel, z, y, x), pre-corrected for round-to-round movement.
        chn_base: index of channel to use as base to register all other channels against

    """
    logging.info('Registering with round')
    data_list = []
    data_fft_base = best_fft(data_shifted[chn_base])
    for chn in range(data_shifted.shape[0]):
        if chn != chn_base:
            data_fft = best_fft(data_shifted[chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base,
                                                                       data_fft,
                                                                       upsample_factor=10,
                                                                       space='fourier')
            data_list.append((chn, reg_shift, error, diffphase))
            logging.info('  Channel %d shift: %s', chn, reg_shift)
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
    logging.info('Applying full registration shift')
    data_full = np.zeros_like(data)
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
                logging.info('  Round %d, channel %d: %s', rnd, chn, shift)
                data_full[rnd][chn] = ndimage.shift(data[rnd][chn], shift)
            else:
                data_full[rnd][chn] = data[rnd][chn]
    return data_full
