"""Library for deconvolving large image stacks."""
import time

from distributed.worker import logger
from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np
import pygorpho as pg
import tensorflow as tf


class DeconvolveError(Exception):
    """Error occurred in StarMap Deconvolution code."""


# TODO: try pad_mode='2357' as recommended in following issue.  First time trying it gave a problem:
# "Invalid argument: Paddings must be non-negative: -4 -4"
# https://github.com/hammerlab/flowdec/issues/29

#ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, start_mode='input').initialize()

SESSION_CONFIG = tf.compat.v1.ConfigProto()
# allow_growth=True will allocate memory as needed rather than preemptively
SESSION_CONFIG.gpu_options.allow_growth = True
SESSION_CONFIG.gpu_options.per_process_gpu_memory_fraction = 0.5


def deconvolve_dataset(data, psfs, iters, tophat_selem=None):
    return {rnd: deconvolve_round(data_rnd, psfs, iters, tophat_selem) for rnd, data_rnd in data.items()}


def deconvolve_round(data, psfs, iters, tophat_selem=None):
    if psfs.shape[0] != data.shape[0]:
        raise DeconvolveError('Got different # channels for psf (%d) and data (%d)' % (psfs.shape[0], data.shape[0]))

    # No depth in channel or z directions
    depth_y = psfs.shape[2] // 2
    depth_x = psfs.shape[3] // 2
    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_y += tophat_selem.shape[1] // 2
        depth_x += tophat_selem.shape[2] // 2
    depth = (0, 0, depth_y, depth_x)
    logger.info('deconvolve map_overlap depth=%s', depth)
    return data.map_overlap(deconvolve_chunk,
                            depth=depth,
                            dtype=data.dtype,
                            psfs=psfs,
                            iters=iters,
                            tophat_selem=tophat_selem)


def deconvolve_chunk(chunk, psfs, iters, tophat_selem=None):
    logger.info('Starting deconvolve_chunk with shape %s', chunk.shape)
    if psfs.shape[0] != chunk.shape[0]:
        raise DeconvolveError('# PSF channels (%d) need to be the same as the # data channels (%d)' %
                              (psfs.shape[0], chunk.shape[0]))

    chunk_start = time.time()

    data_deconv = np.zeros(chunk.shape, dtype=np.float)
    for chn in range(chunk.shape[0]):

        # Data is uint, which cannot be used after bg subtractions, as some pixels will be
        # slightly negative.
        # Choosing to use float instead of int, expecting better precision and convergence
        # in both tophat and deconvolution.  (untested if this is true)
        data = chunk[chn].astype(np.float)

        if tophat_selem is not None:
            tophat_start = time.time()

            # Tophat filter: data - dilate(erode(data))
            # CPU-based implementations (i.e. skimage, ndimage) are orders of magnitude too slow
            # chunk_to_deconv = morphology.white_tophat(chunk[chn], tophat_selem)

            # pygorpho has a GPU-based implementation of erode and dilate
            # Need to use a block_size equal to the whole chunk, otherwise there are artefacats
            # at the block boundaries.
            tmp = pg.flat.erode(data, tophat_selem, block_size=data.shape)
            tmp = pg.flat.dilate(tmp, tophat_selem, block_size=data.shape)
            chunk_to_deconv = data - tmp

            tophat_end = time.time()
            logger.info('...tophat: %.1f seconds', tophat_end - tophat_start)
        else:
            chunk_to_deconv = data

        deconv_start = time.time()
        acq = fd_data.Acquisition(data=chunk_to_deconv, kernel=psfs[chn])
        res = ALGO.run(acq, niter=iters, session_config=SESSION_CONFIG)
        deconv_end = time.time()

        logger.info('...deconv: %.1f seconds', deconv_end - deconv_start)

        data_deconv[chn] = res.data

    chunk_end = time.time()
    logger.info('chunk done in %.1f seconds', chunk_end - chunk_start)

    return data_deconv


def ellipsoid(radius_z, radius_y, radius_x, dtype=np.uint8):
    """Return a ellipsoid for use as a structuring element in morphology and filtering algorithms."""
    num_z = (2 * radius_z + 1) * 1j
    num_y = (2 * radius_y + 1) * 1j
    num_x = (2 * radius_x + 1) * 1j
    grid_z, grid_y, grid_x = np.mgrid[-radius_z:radius_z:num_z, -radius_y:radius_y:num_y, -radius_x:radius_x:num_x]
    distance_sq = (grid_z / radius_z)**2 + (grid_y / radius_y)**2 + (grid_x / radius_x)**2
    return np.array(distance_sq <= 1, dtype=dtype)
