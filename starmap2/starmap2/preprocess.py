"""Library for deconvolving large image stacks."""
import time

import cupy as cp
from cupyimg.scipy import ndimage as cu_ndi
import dask.array as da
from distributed.worker import logger
from flowdec import restoration as fd_restoration
from flowdec import data as fd_data
import numpy as np
import tensorflow as tf
import xarray as xr


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


# TODO: try pad_mode='2357' as recommended in following issue.  First time trying it gave a problem:
# "Invalid argument: Paddings must be non-negative: -4 -4"
# https://github.com/hammerlab/flowdec/issues/29

#ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, start_mode='input').initialize()

SESSION_CONFIG = tf.compat.v1.ConfigProto()
# allow_growth=True will allocate memory as needed rather than preemptively
SESSION_CONFIG.gpu_options.allow_growth = True
SESSION_CONFIG.gpu_options.per_process_gpu_memory_fraction = 0.5


def preprocess(data, psfs, chunk_xy, iters, tophat_selem=None, filter_sigma=None):
    data_dask = data.counts.data
    psfs_dask = psfs.psf.data
    result = preprocess_dask(data_dask, psfs_dask, chunk_xy, iters, tophat_selem, filter_sigma)
    data_preprocess = xr.DataArray(result,
                                   dims=data.counts.dims,
                                   coords=data.counts.coords,
                                   name='counts',
                                   attrs=data.counts.attrs)
    return data_preprocess.to_dataset()


def preprocess_dask(data, psf, chunk_xy, iters, tophat_selem=None, filter_sigma=None):
    data = data.rechunk((1, 1, -1, chunk_xy, chunk_xy))
    psf = psf.rechunk((1, -1, -1, -1))

    # No depth in channel or z directions
    depth_y = psf.shape[2] // 2
    depth_x = psf.shape[3] // 2
    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_y += tophat_selem.shape[1] // 2
        depth_x += tophat_selem.shape[2] // 2
    if filter_sigma is not None:
        depth_y += filter_sigma
        depth_x += filter_sigma
    depth = (0, 0, 0, depth_y, depth_x)

    return map_overlap_deconv(func=preprocess_chunk,
                              arr=data,
                              psf=psf,
                              depth=depth,
                              boundary='reflect',
                              dtype=data.dtype,
                              iters=iters,
                              tophat_selem=tophat_selem,
                              filter_sigma=filter_sigma)


# Adapted from dask.array.map_overlap
def map_overlap_deconv(func, arr, psf, depth, boundary=None, trim=True, **kwargs):
    depth2 = da.overlap.coerce_depth(arr.ndim, depth)
    boundary2 = da.overlap.coerce_boundary(arr.ndim, boundary)

    for i in range(arr.ndim):
        if isinstance(depth2[i], tuple) and boundary2[i] != "none":
            raise NotImplementedError("Asymmetric overlap is currently only implemented "
                                      "for boundary='none', however boundary for dimension "
                                      "{} is {}".format(i, boundary2[i]))

    assert all(type(c) is int for cc in arr.chunks for c in cc)
    arr_overlap = da.overlap.overlap(arr, depth=depth2, boundary=boundary2)
    assert all(type(c) is int for cc in arr_overlap.chunks for c in cc)

    arr_result = da.map_blocks(func, arr_overlap, psf, **kwargs)

    assert all(type(c) is int for cc in arr_result.chunks for c in cc)
    if trim:
        return da.overlap.trim_internal(arr_result, depth2, boundary2)
    else:
        return arr_result


def preprocess_chunk(chunk, psf, iters, tophat_selem=None, filter_sigma=None):
    orig_shape = chunk.shape
    logger.info('Starting preprocessing with shape %s', orig_shape)

    chunk = chunk.squeeze()
    psf = psf.squeeze()

    chunk_start = time.time()

    if tophat_selem is not None:
        tophat_start = time.time()

        # Tophat filter: data - dilate(erode(data))
        # Our structuring elements are small, often leaving jagged edges,
        # so a small Gaussian blur is applied to the background estimate.
        # Conversion to float32 is not needed for erosion/dilation, but only for
        # Gaussian blur.
        data_gpu = cp.asarray(chunk)
        tmp = cu_ndi.grey_erosion(data_gpu, footprint=tophat_selem)
        tmp = cu_ndi.grey_dilation(tmp, footprint=tophat_selem)
        if filter_sigma:
            tmp = cu_ndi.gaussian_filter(tmp, sigma=filter_sigma)
        cp.subtract(data_gpu, tmp, out=tmp)

        # Have to convert back to numpy, as there is no way to handoff from cupy to tensorflow.
        chunk_to_deconv = cp.asnumpy(tmp)

        tophat_end = time.time()
        logger.info('...tophat: %.1f seconds', tophat_end - tophat_start)
    else:
        chunk_to_deconv = chunk

    deconv_start = time.time()
    acq = fd_data.Acquisition(data=chunk_to_deconv, kernel=psf)
    res = ALGO.run(acq, niter=iters, session_config=SESSION_CONFIG)
    deconv_end = time.time()

    logger.info('...deconv: %.1f seconds', deconv_end - deconv_start)

    chunk_end = time.time()
    logger.info('chunk done in %.1f seconds', chunk_end - chunk_start)

    return res.data.reshape(orig_shape)


def ellipsoid(radius_z, radius_y, radius_x, dtype=np.uint8):
    """Return a ellipsoid for use as a structuring element in morphology and filtering algorithms."""
    num_z = (2 * radius_z + 1) * 1j
    num_y = (2 * radius_y + 1) * 1j
    num_x = (2 * radius_x + 1) * 1j
    grid_z, grid_y, grid_x = np.mgrid[-radius_z:radius_z:num_z, -radius_y:radius_y:num_y, -radius_x:radius_x:num_x]
    distance_sq = (grid_z / radius_z)**2 + (grid_y / radius_y)**2 + (grid_x / radius_x)**2
    return np.array(distance_sq <= 1, dtype=dtype)
