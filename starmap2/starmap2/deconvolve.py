"""Library for deconvolving large image stacks."""

import logging
import multiprocessing
import time

from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np
import tensorflow as tf


def deconvolve_stack(data, psfs, iters, xy_size, xy_num):
    return {rnd: deconvolve_round(data_rnd, psfs, iters, xy_size, xy_num) for rnd, data_rnd in data.items()}


def deconvolve_round(data, psfs, iters, xy_size, xy_num):
    if data.ndim != 4:
        raise ValueError('Deconvolution needs 4-d data (czyx).  Provided shape: %s' % data.shape)
    if psfs.ndim != 4:
        raise ValueError('Deconvolution needs 4-d PSFs (czyx).  Provided shape: %s' % psfs.shape)

    chunk_y = (xy_size - psfs.shape[2]) * xy_num
    chunk_x = (xy_size - psfs.shape[3]) * xy_num
    chunks = (data.shape[0], data.shape[1], chunk_y, chunk_x)
    logging.debug('chunks %s', chunks)

    data = data.rechunk(chunks)
    depth = (0, 0) + tuple(s // 2 for s in psfs.shape[1:])  # No depth in channel or z directions
    logging.debug('depth %s', depth)
    return data.map_overlap(deconvolve_chunk_in_process,
                            depth=depth,
                            dtype=data.dtype,
                            psfs=psfs,
                            iters=iters,
                            xy_size=xy_size)


def deconvolve_chunk_in_process(chunk, psfs, iters, xy_size):
    with multiprocessing.Pool(1) as pool:
        return pool.apply(deconvolve_chunk, (chunk, psfs, iters, xy_size))


def deconvolve_chunk(chunk, psfs, iters, xy_size):
    logging.info('Starting deconvolve_chunk with shape %s', chunk.shape)
    chunk_start = time.time()

    session_config = tf.compat.v1.ConfigProto()
    session_config.gpu_options.allow_growth = True
    session_config.gpu_options.per_process_gpu_memory_fraction = 1.0

    # Only create algo instance inside a process, otherwise TF will hold memory and blow up in size.
    # Use pad_mode='2357' as recommended in following issue.  Find it saves time, though not memory.
    # https://github.com/hammerlab/flowdec/issues/29
    # algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()

    data_deconv = np.zeros(chunk.shape, dtype=chunk.dtype)
    depth_y = psfs.shape[2] // 2
    depth_x = psfs.shape[3] // 2
    step_y = xy_size - psfs.shape[2]
    step_x = xy_size - psfs.shape[3]

    for chn in range(chunk.shape[0]):
        if chn >= psfs.shape[0]:
            data_deconv[chn] = chunk[chn]
            continue

        for y in range(0, chunk.shape[2] - psfs.shape[2], step_y):
            ymin_chunk = y
            ymax_chunk = min(y + xy_size, chunk.shape[2])
            ymin_deconv = ymin_chunk + depth_y
            ymax_deconv = ymax_chunk - depth_y
            for x in range(0, chunk.shape[3] - psfs.shape[3], step_x):
                xmin_chunk = x
                xmax_chunk = min(x + xy_size, chunk.shape[3])
                xmin_deconv = xmin_chunk + depth_x
                xmax_deconv = xmax_chunk - depth_x

                chunk_inner = chunk[chn, :, ymin_chunk:ymax_chunk, xmin_chunk:xmax_chunk]

                logging.debug('chunk_inner: y=%s, x=%s', (ymin_chunk, ymax_chunk), (xmin_chunk, xmax_chunk))
                logging.debug('data_deconv: y=%s, x=%s', (ymin_deconv, ymax_deconv), (xmin_deconv, xmax_deconv))
                logging.debug('chunk_inner shape=%s', chunk_inner.shape)

                deconv_start = time.time()
                acq = fd_data.Acquisition(data=chunk_inner, kernel=psfs[chn])
                res = algo.run(acq, niter=iters, session_config=session_config)
                deconv_end = time.time()

                logging.info('...deconv done in %.1f seconds', deconv_end - deconv_start)
                result = res.data[:, depth_y:-depth_y, depth_x:-depth_x]
                data_deconv[chn, :, ymin_deconv:ymax_deconv, xmin_deconv:xmax_deconv] = result.astype(data_deconv.dtype)

    chunk_end = time.time()
    logging.info('chunk done in %.1f seconds', chunk_end - chunk_start)
    return data_deconv
