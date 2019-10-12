import logging

import dask.array as da
import numpy as np
from numpy import fft  # from scipy import fft
import pandas as pd
from scipy import ndimage
from skimage import transform
from skimage import feature


def register(data, chn_base):
    data_eq = equalize(data, chn_base)
    df_chn, data_chn_shifted = chn_reg(data_eq)
    df_rnd = rnd_reg(data_chn_shifted, chn_base)
    data_reg = full_reg(data_eq, df_chn, df_rnd)
    return df_chn, df_rnd, data_reg

def register_list(data_list):
    """Using first image as a base, register subsequent data items using 3-d translations."""
    df_data = []
    data_fft_base = fft.fftn(data_list[0])
    for index in range(1, len(data_list)):
        data_fft = fft.fftn(data_list[index])
        reg_shift, error, diffphase = feature.register_translation(data_fft_base, data_fft, upsample_factor=10, space='fourier')
        df_data.append((index, reg_shift, error, diffphase))
    return pd.DataFrame(df_data, columns=['index', 'reg_shift', 'error', 'diffphase'])

def equalize(data, chn_base):
    """For each round, equalize every channel's histogram to the base channel's histogram."""

    # Parallel implementation, using dask arrays.
    def equalize_block(ar, block_id=None):
        chn = block_id[1]
        if chn == chn_base:
            return ar
        rnd = block_id[0]
        return transform.match_histograms(ar, data[rnd:rnd+1, chn_base:chn_base+1])

    # Chunk data to round+channel granularity.
    chunks = [1, 1] + list(data.shape[2:]) 
    data_eq_da = da.from_array(data, chunks=chunks)

    # Map the computation over each of the chunks.
    result = data_eq_da.map_blocks(equalize_block, dtype=data.dtype)
    return result.compute()


def chn_reg(data):
    data_list = []
    data_shifted = np.zeros_like(data)
    data_shifted[0] = data[0]  # Register everything against round 0
    for chn in range(data.shape[1]):
        logging.info('Registering within channel %d', chn)
        data_fft_base = fft.fftn(data[0][chn])
        for rnd in range(1, data.shape[0]):
            data_fft = fft.fftn(data[rnd][chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base, data_fft, upsample_factor=10, space='fourier')
            data_shifted[rnd][chn] = ndimage.shift(data[rnd][chn], reg_shift)
            data_list.append((rnd, chn, reg_shift, error, diffphase))
            logging.info('  Round %d shift: %s', rnd, reg_shift)
    df = pd.DataFrame(data_list, columns=['rnd', 'chn', 'reg_shift', 'error', 'diffphase'])
    data_shifted = data_shifted.sum(axis=0)
    return df.set_index(['rnd', 'chn']), data_shifted

def rnd_reg(data_shifted, chn_base):
    logging.info('Registering across channels')
    data_list = []
    data_fft_base = fft.fftn(data_shifted[chn_base])
    for chn in range(data_shifted.shape[0]):
        if chn != chn_base:
            data_fft = fft.fftn(data_shifted[chn])
            reg_shift, error, diffphase = feature.register_translation(data_fft_base, data_fft, upsample_factor=10, space='fourier')
            data_list.append((chn, reg_shift, error, diffphase))
            logging.info('  Channel %d shift: %s', chn, reg_shift)
    df = pd.DataFrame(data_list, columns=['chn', 'reg_shift', 'error', 'diffphase'])
    return df.set_index(['chn'])

def full_reg(data, df_chn, df_rnd):
    logging.info('Applying full registration shift')
    data_full = np.zeros_like(data)
    for chn in range(data.shape[1]):
        shift_rnd = df_rnd.loc[chn].reg_shift if chn in df_rnd.index else None
        for rnd in range(data.shape[0]):
            shift_chn = df_chn.loc[rnd, chn].reg_shift if (rnd, chn) in df_chn.index else None
            if shift_chn is not None or shift_rnd is not None:
                shift = np.array([0.,0.,0.])
                if shift_chn is not None:
                    shift += shift_chn
                if shift_rnd is not None:
                    shift += shift_rnd
                logging.info('  Round %d, channel %d: %s', rnd, chn, shift)
                data_full[rnd][chn] = ndimage.shift(data[rnd][chn], shift)
            else:
                data_full[rnd][chn] = data[rnd][chn]
    return data_full
