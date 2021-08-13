"""Library for doing background removal and deconvolution on parallel chunks."""
import logging

import dask.array as da
import numpy as np

from . import deconvolution, filters

logger = logging.getLogger(__name__)


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


# Found deconv uses 12GB on GPU when:
# - ~300 z-slices
# - xy chunks for 256
# - PSF 32x96x96
# - multiplier of 1.3 **
# - dtype was float64 **
# This is about the largest we want, so keep the block size below near 256^3.
# TODO: Revisit this default.  Now using a fixed multiplier of 0.5 and dtype of float32
def preprocess_image(
    image,
    bg_subtract,
    tophat_selem,
    tophat_filter_sigma,
    deconv_psf,
    deconv_iters,
    block_size_voxels=2 ** 24,
):
    """Apply background filtering and run deconvolution on a dask.array.

    Parameters
    ----------
    image : 3d np.array
        Data to filter and deconvolve.
    bg_subtract: float
        Number to subtract from the image.  Used for camera noise.
    tophat_selem : 3d np.array
        Structuring element of the top-hat transform used in background estimation.
    tophat_filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate with top-hat transform.
    deconv_psf : 3d np.array
        PSF for deconvolutions
    deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.

    Returns
    -------
    data_preprocessed: dask.Array shaped like `data`
    """
    image = da.asarray(image).astype(np.float32)
    if bg_subtract is not None:
        image = da.clip(image - bg_subtract, 0, None)

    # Take a fastpath if no GPU work is needed.
    if deconv_psf is None and tophat_selem is None and tophat_filter_sigma is None:
        return image

    if deconv_psf is not None:
        assert image.ndim == deconv_psf.ndim
        deconv_psf = deconv_psf.astype(np.float32)
        depth = np.array(deconv_psf.shape) // 2
    else:
        depth = np.zeros(image.ndim, dtype=np.int64)

    if tophat_selem is not None:
        depth = np.maximum(depth, tophat_selem.shape)

    if tophat_filter_sigma is not None:
        depth = np.maximum(depth, tophat_filter_sigma, dtype=np.int64)

    depth = tuple(depth)
    logger.info("preprocessing depth is set to %s", depth)

    block_size_limit = block_size_voxels * image.itemsize
    image = image.rechunk("auto", block_size_limit=block_size_limit)
    logger.info("deconv chunks set to %s", image.chunks)

    return da.map_overlap(
        preprocess_chunk,
        image,
        depth=depth,
        boundary="reflect",
        dtype=np.float32,
        tophat_selem=tophat_selem,
        tophat_filter_sigma=tophat_filter_sigma,
        psf=deconv_psf,
        deconv_iters=deconv_iters,
    )


def preprocess_chunk(
    chunk, tophat_selem, tophat_filter_sigma, psf, deconv_iters, block_info=None
):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk)

    if tophat_selem is not None:
        chunk_cp = filters.dots(chunk_cp, tophat_selem, tophat_filter_sigma)

    if psf is not None:
        psf_cp = cp.asarray(psf)
        chunk_cp = deconvolution.deconvolve(chunk_cp, psf_cp, deconv_iters)

    return cp.asnumpy(chunk_cp)
