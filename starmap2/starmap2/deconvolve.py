"""Library for deconvolving large image stacks."""

import logging
import multiprocessing
import time

from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np
import tensorflow as tf


def deconvolve_stack(data, psfs, iters):
    if data.ndim != 5:
        raise ValueError('Deconvolution is done on full 5-d stack (rczyx).  Provided shape: %s' % data.shape)
    if psfs.ndim != 4:
        raise ValueError('Deconvolution needs 4-d PSFs (czyx).  Provided shape: %s' % psfs.shape)
    chunks = (1, -1, -1, 1024 - psfs.shape[2], 1024 - psfs.shape[3])
    data = data.rechunk(chunks)
    psf_half_shape = (0, 0) + tuple(s // 2 for s in psfs.shape[1:])
    return data.map_overlap(deconvolve_chunk_in_process, depth=psf_half_shape, psfs=psfs, iters=iters, dtype=data.dtype)


def deconvolve_chunk_in_process(chunk, psfs, iters):
    with multiprocessing.Pool(1) as pool:
        return pool.apply(deconvolve_chunk, (chunk, psfs, iters))


def deconvolve_chunk(chunk, psfs, iters):
    chunk_start = time.time()

    session_config = tf.compat.v1.ConfigProto()
    session_config.gpu_options.allow_growth = True
    session_config.gpu_options.per_process_gpu_memory_fraction = 1.0

    # Only create algo instance inside a process, otherwise TF will hold memory and blow up in size.
    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()

    data = []
    for chunk_rnd in chunk:
        data_rnd = []
        for chn, chunk_chn in enumerate(chunk_rnd):
            start = time.time()
            acq = fd_data.Acquisition(data=chunk_chn, kernel=psfs[chn])
            res = algo.run(acq, niter=iters, session_config=session_config)
            end = time.time()
            logging.info('...channel done in %.1f seconds', end - start)
            data_rnd.append(res.data.astype(chunk.dtype))
        data.append(np.stack(data_rnd))

    chunk_end = time.time()
    logging.info('...chunk done in %.1f seconds', chunk_end - chunk_start)
    return np.stack(data)
