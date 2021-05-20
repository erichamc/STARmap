"""Library for doing background removal and deconvolution on parallel chunks."""
import logging

import dask.array as da
import numpy as np

from starmap import random_utils, utils

from . import deconvolution, filters

logger = logging.getLogger(__name__)


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


# Found deconv uses 12GB on GPU when:
# - ~300 z-slices
# - xy chunks for 256
# - PSF 32x96x96
# - multiplier of 1.3
# This is about the largest we want, so keep the block size below near 256^3.
def preprocess_image(
    image,
    deconv_psf,
    deconv_depth_psf_multiplier,
    deconv_iters,
    tophat_selem,
    filter_sigma,
    bg_subtract,
    block_size_voxels=2 ** 24,
):
    """Apply background filtering and run deconvolution on a dask.array.

    Parameters
    ----------
    image : 3d np.array
        Data to filter and deconvolve.
    deconv_psf : 3d np.array
        PSF for deconvolutions
    deconv_depth_psf_multiplier : int
        Number of PSF widths to include around a chunk's edges during deconvolution.
    deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.
    tophat_selem : 3d np.array
        Structuring element of the top-hat transform used in background estimation.
    filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate post-top-hat transform.
    bg_subtract: float
        Number to subtract from the image.  Used for camera noise.

    Returns
    -------
    data_preprocessed: dask.Array shaped like `data`
    """
    image = image.astype(np.float64)

    if deconv_psf is not None:
        deconv_psf = deconv_psf.astype(np.float64)
        # The deconvolution is an iterative algorithm using a PSF, which means a pixel
        # near a chunk edge can be affected by pixels many PSF-widths away.  The user must
        # empirically set this multiplier based on their data and PSF size.
        depth_z = int(deconv_psf.shape[0] * deconv_depth_psf_multiplier)
        depth_y = int(deconv_psf.shape[1] * deconv_depth_psf_multiplier)
        depth_x = int(deconv_psf.shape[2] * deconv_depth_psf_multiplier)
    else:
        depth_z = 0
        depth_y = 0
        depth_x = 0

    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_z = max(depth_z, tophat_selem.shape[0])
        depth_y = max(depth_y, tophat_selem.shape[1])
        depth_x = max(depth_x, tophat_selem.shape[2])

    if filter_sigma is not None:
        if isinstance(filter_sigma, int):
            depth_z = max(depth_z, filter_sigma)
            depth_y = max(depth_y, filter_sigma)
            depth_x = max(depth_x, filter_sigma)
        else:
            depth_z = max(depth_z, filter_sigma[0])
            depth_y = max(depth_y, filter_sigma[1])
            depth_x = max(depth_x, filter_sigma[2])

    depth = (0, 0, depth_z, depth_y, depth_x)
    logger.info("preprocessing depth is set to %s", depth)

    block_size_limit = block_size_voxels * image.itemsize
    image = da.asarray(image).rechunk("auto", block_size_limit=block_size_limit)
    logger.info("deconv chunks set to %s", image.chunks)

    return utils.map_overlap_multi(
        func=preprocess_chunk,
        arr=image,
        aux=deconv_psf,
        depth=depth,
        boundary="reflect",
        dtype=np.float64,
        deconv_iters=deconv_iters,
        tophat_selem=tophat_selem,
        filter_sigma=filter_sigma,
        bg_subtract=bg_subtract,
    )


def preprocess_chunk(
    chunk, psf, deconv_iters, tophat_selem, filter_sigma, bg_subtract, block_info=None
):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk, dtype=np.float64)

    if bg_subtract is not None:
        if not isinstance(bg_subtract, bool):
            chunk_cp = cp.clip(chunk_cp - bg_subtract, 0)
        elif bg_subtract:
            seed = random_utils.info2seed(block_info, "preprocess")
            bg_est = filters.background(chunk, seed)
            chunk_cp = cp.clip(chunk_cp - bg_est, 0)

    if tophat_selem is not None:
        chunk_cp = filters.dots(chunk_cp, tophat_selem, filter_sigma)

    if psf is not None:
        psf_cp = cp.asarray(psf, dtype=np.float64)
        chunk_cp = deconvolution.deconvolve(chunk_cp, psf_cp, deconv_iters)

    return cp.asnumpy(chunk_cp)
