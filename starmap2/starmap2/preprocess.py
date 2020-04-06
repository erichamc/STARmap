"""Library for doing background removal and deconvolution on parallel chunks."""

import cupy as cp
import dask.array as da
import numpy as np
import tensorflow as tf
import xarray as xr
from cupyimg.scipy import ndimage as cu_ndi
from flowdec import data as fd_data
from flowdec import restoration as fd_restoration


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


# Setup the deconvolver once, as it is expensive.
# TODO: try pad_mode='2357' as recommended in following issue.  First time trying it gave a problem:
# "Invalid argument: Paddings must be non-negative: -4 -4"
# https://github.com/hammerlab/flowdec/issues/29
#ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, start_mode='input').initialize()


def preprocess(data, psfs, chunk_xy, deconv_iters, tophat_selem=None, filter_sigma=None):
    """Apply background filtering and run deconvolution on a StarMap xarray.Dataset.

    Args:
      data: xarray Dataset containing a `counts` DataArray with dimensions: round, channel, z, y, x.
      psfs: xarray Dataset containing a `psf` DataArray with dimensions: channel, z, y, x.
      chunk_xy: The size in x and y to make chunks for parallelization (size constrained by GPU memory)
      deconv_iters: Number of iterations to perform of the Richardson-Lucy deconvolution step.
      tophat_selem: 3d structuring element of the top-hat transform used in background estimation.
      filter_sigma: Size of the Gaussian fiter to run on background estimate post-top-hat transform.

    Returns:
       xarray.DataSet like `data`
    """
    data_dask = data.counts.data
    psfs_dask = psfs.psf.data
    result = preprocess_dask(data_dask, psfs_dask, chunk_xy, deconv_iters, tophat_selem, filter_sigma)
    data_preprocess = xr.DataArray(result,
                                   dims=data.counts.dims,
                                   coords=data.counts.coords,
                                   name='counts',
                                   attrs=data.counts.attrs)
    data_final = data_preprocess.to_dataset()
    data_final.attrs = data.attrs
    return data_final


def preprocess_dask(data, psf, chunk_xy, deconv_iters, tophat_selem=None, filter_sigma=None):
    """Apply background filtering and run deconvolution on a dask.array.

    Args:
      data: dask.array with dimensions: round, channel, z, y, x.
      psfs: dask.array with dimensions: channel, z, y, x.
      chunk_xy: The size in x and y to make chunks for parallelization (size constrained by GPU memory)
      deconv_iters: Number of iterations to perform of the Richardson-Lucy deconvolution step.
      tophat_selem: 3d structuring element of the top-hat transform used in background estimation.
      filter_sigma: Size of the Gaussian fiter to run on background estimate post-top-hat transform.

    Returns:
      dask.array shaped like `data`
    """
    # Rechunk data so that each round-channel is processed independently.  The psf is also
    # chunked by channel, so that the map_overlap will broadcast it across all rounds.
    # The z-dimension is always a single-chunk.
    data = data.rechunk((1, 1, -1, chunk_xy, chunk_xy))  # round, channel, z, y, x
    psf = psf.rechunk((1, -1, -1, -1))  # channel, z, y, x

    # Depth in just y and x.
    depth_y = psf.shape[2] // 2
    depth_x = psf.shape[3] // 2

    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_y += tophat_selem.shape[1] // 2
        depth_x += tophat_selem.shape[2] // 2

    if filter_sigma is not None:
        depth_y += filter_sigma
        depth_x += filter_sigma

    return map_overlap_deconv(func=preprocess_chunk,
                              arr=data,
                              psf=psf,
                              depth=(0, 0, 0, depth_y, depth_x),
                              boundary='reflect',
                              dtype=data.dtype,
                              deconv_iters=deconv_iters,
                              tophat_selem=tophat_selem,
                              filter_sigma=filter_sigma)


# Adapted from dask.array.map_overlap
def map_overlap_deconv(func, arr, psf, depth, boundary=None, trim=True, **kwargs):
    """Variation on map_overlap that maps both the data array and the psf, with overlaps in the data array."""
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


def preprocess_chunk(chunk, psf, deconv_iters, tophat_selem=None, filter_sigma=None):
    """Apply background removal followed by deconvolution.

    Args:
      chunk: numpy.array of data.  Must squeeze to same dimensions as `psf` squeezes to.
      psf: dask.array of PSF to use for deconvolution.  Must squeeze to same dimensions as `chunk` squeezes to.
      deconv_iters: Number of iterations to perform of the Richardson-Lucy deconvolution step.
      tophat_selem: Structuring element of the top-hat transform used in background estimation.
      filter_sigma: Size of the Gaussian fiter to run on post-top-hat background estimation, prior
                    to subtraction.
    """
    orig_shape = chunk.shape

    chunk = chunk.squeeze(axis=(0, 1))
    psf = psf.squeeze(axis=0)

    if tophat_selem is not None:
        chunk_to_deconv, _ = signal_filter(chunk, tophat_selem, filter_sigma)
    else:
        chunk_to_deconv = chunk

    result = deconv(chunk_to_deconv, psf, deconv_iters)
    return result.reshape(orig_shape)


def signal_filter(chunk, tophat_selem, filter_sigma=None):
    """Remove background, using a top-hat transform followed by a Gaussian filter for background estimation.

    Tophat background is an erosion followed by a dilation.

    Runs on GPU via cupy.

    If the structuring elements is small, it can leave jagged edges, so an optional Gaussian blur
    can be applied to the background estimate.
    """
    data_gpu = cp.asarray(chunk)
    tmp = cu_ndi.grey_erosion(data_gpu, footprint=tophat_selem)
    tmp = cu_ndi.grey_dilation(tmp, footprint=tophat_selem)
    if filter_sigma:
        tmp = cu_ndi.gaussian_filter(tmp, sigma=filter_sigma)
    cp.subtract(data_gpu, tmp, out=tmp)

    # Have to convert back to numpy, as there is no way to handoff from cupy to tensorflow.
    return cp.asnumpy(tmp)


def deconv(image, psf, iters, gpu_memory_fraction=0.5):
    """Run iterative Richardson-Lucy deconvolution on 3-d image and PSF.

    Runs on GPU via Tensorflow.
    """
    # Setup Tensorflow so that it will not grab all available GPU memory.
    session_config = tf.compat.v1.ConfigProto()
    # allow_growth=True will allocate memory as needed rather than preemptively
    session_config.gpu_options.allow_growth = True
    session_config.gpu_options.per_process_gpu_memory_fraction = gpu_memory_fraction

    acq = fd_data.Acquisition(data=image, kernel=psf)
    res = ALGO.run(acq, niter=iters, session_config=session_config)
    return res.data


def ellipsoid(radius_z, radius_y, radius_x, dtype=np.uint8):
    """Return a ellipsoid for use as a structuring element in morphology and filtering algorithms."""
    num_z = (2 * radius_z + 1) * 1j
    num_y = (2 * radius_y + 1) * 1j
    num_x = (2 * radius_x + 1) * 1j
    grid_z, grid_y, grid_x = np.mgrid[-radius_z:radius_z:num_z, -radius_y:radius_y:num_y, -radius_x:radius_x:num_x]
    distance_sq = (grid_z / radius_z)**2 + (grid_y / radius_y)**2 + (grid_x / radius_x)**2
    return np.array(distance_sq <= 1, dtype=dtype)
