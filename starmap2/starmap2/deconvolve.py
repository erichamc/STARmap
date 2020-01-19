"""Library for deconvolving large image stacks."""

import logging
import multiprocessing
import time

from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np
import tensorflow as tf


def deconvolve_stack(data, psfs, iters, xy_size, xy_num):
    return [deconvolve_round(data_rnd, psfs, iters, xy_size, xy_num) for data_rnd in data]


def deconvolve_round(data, psfs, iters, xy_size, xy_num):
    logging.info('rnd')
    if data.ndim != 4:
        raise ValueError('Deconvolution needs 4-d data (czyx).  Provided shape: %s' % data.shape)
    if psfs.ndim != 4:
        raise ValueError('Deconvolution needs 4-d PSFs (czyx).  Provided shape: %s' % psfs.shape)

    chunk_y = (xy_size - psfs.shape[2]) * xy_num
    chunk_x = (xy_size - psfs.shape[3]) * xy_num
    chunks = (-1, -1, chunk_y, chunk_x)

    data = data.rechunk(chunks)
    psf_half_shape = (0, ) + tuple(s // 2 for s in psfs.shape[1:])
    return data.map_overlap(deconvolve_chunk_in_process,
                            depth=psf_half_shape,
                            dtype=data.dtype,
                            psfs=psfs,
                            iters=iters,
                            xy_size=xy_size)


def deconvolve_chunk_in_process(chunk, psfs, iters, xy_size):
    with multiprocessing.Pool(1) as pool:
        return pool.apply(deconvolve_chunk, (chunk, psfs, iters, xy_size))


def deconvolve_chunk(chunk, psfs, iters, xy_size):
    chunk_start = time.time()

    session_config = tf.compat.v1.ConfigProto()
    session_config.gpu_options.allow_growth = True
    session_config.gpu_options.per_process_gpu_memory_fraction = 1.0

    # Only create algo instance inside a process, otherwise TF will hold memory and blow up in size.
    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()

    data_deconv = np.zeros_like(chunk)
    depth_y = psfs.shape[2] // 2
    depth_x = psfs.shape[3] // 2
    step_y = xy_size - psfs.shape[2]
    step_x = xy_size - psfs.shape[3]

    for chn in range(chunk.shape[0]):
        logging.info('chn: %s', chn)
        for y in range(depth_y, chunk.shape[2], step_y):
            ymin_pad = depth_y
            ymin = y - ymin_pad

            ymax_pad = -depth_y
            ymax = y + step_y - ymax_pad
            if ymax > chunk.shape[2]:
                ymax = y + step_y
                ymax_pad = None

            for x in range(depth_x, chunk.shape[3], step_x):

                xmin_pad = depth_x
                xmin = x - xmin_pad

                xmax_pad = -depth_x
                xmax = x + step_x - xmax_pad
                if xmax > chunk.shape[3]:
                    xmax = x + step_x
                    xmax_pad = None

                chunk_inner = chunk[chn, :, ymin:ymax, xmin:xmax]

                deconv_start = time.time()
                acq = fd_data.Acquisition(data=chunk_inner, kernel=psfs[chn])
                res = algo.run(acq, niter=iters, session_config=session_config)
                deconv_end = time.time()
                logging.debug('chunk_inner: y=%s, x=%s', (ymin, ymax), (xmin, xmax))
                logging.info('data_deconv: y=%s, x=%s', (y, y + step_y), (x, x + step_x))
                logging.debug('result     : y=%s, x=%s', (ymin_pad, ymax_pad), (xmin_pad, xmax_pad))
                logging.debug('chunk_inner shape=%s', chunk_inner.shape)
                logging.info('...deconv done in %.1f seconds', deconv_end - deconv_start)

                data_deconv[chn, :, y:y + step_y, x:x + step_x] = res.data[:, ymin_pad:ymax_pad, xmin_pad:xmax_pad]

    chunk_end = time.time()
    logging.debug('...chunk done in %.1f seconds', chunk_end - chunk_start)
    return data_deconv
