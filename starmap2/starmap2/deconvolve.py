"""Library for deconvolving large image stacks."""
import time

from distributed.worker import logger
from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np

# TODO: try pad_mode='2357' as recommended in following issue.  First time trying it gave a problem:
# "Invalid argument: Paddings must be non-negative: -4 -4"
# https://github.com/hammerlab/flowdec/issues/29

#ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, start_mode='input').initialize()


def deconvolve_dataset(data, psfs, iters):
    return {rnd: deconvolve_round(data_rnd, psfs, iters) for rnd, data_rnd in data.items()}


def deconvolve_round(data, psfs, iters):
    depth = (0, 0) + tuple(s // 2 for s in psfs.shape[2:])  # No depth in channel or z directions
    logger.info('deconvolve map_overlap depth=%s', depth)
    return data.map_overlap(deconvolve_chunk, depth=depth, dtype=data.dtype, psfs=psfs, iters=iters)


def deconvolve_chunk(chunk, psfs, iters):
    logger.info('Starting deconvolve_chunk with shape %s', chunk.shape)
    chunk_start = time.time()

    data_deconv = np.zeros(chunk.shape, dtype=chunk.dtype)
    for chn in range(chunk.shape[0]):
        if chn >= psfs.shape[0]:
            data_deconv[chn] = chunk[chn]
            continue

        deconv_start = time.time()

        acq = fd_data.Acquisition(data=chunk[chn], kernel=psfs[chn])
        res = ALGO.run(acq, niter=iters)
        deconv_end = time.time()
        logger.info('...deconv done in %.1f seconds', deconv_end - deconv_start)

        data_deconv[chn] = res.data

    chunk_end = time.time()
    logger.info('chunk done in %.1f seconds', chunk_end - chunk_start)

    return data_deconv
