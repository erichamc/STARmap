"""Library for doing background removal and deconvolution on parallel chunks."""

import cupy as cp
import numpy as np
import tensorflow as tf
import xarray as xr
from cupyimg.scipy import ndimage as cu_ndi
from flowdec import data as fd_data
from flowdec import restoration as fd_restoration

from starmap2 import utils


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


# Setup the deconvolver once, as it is expensive.
# TODO: try pad_mode='2357' as recommended in following issue.  First time trying it gave a problem:
# "Invalid argument: Paddings must be non-negative: -4 -4"
# https://github.com/hammerlab/flowdec/issues/29
#ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, pad_mode='2357').initialize()
ALGO = fd_restoration.RichardsonLucyDeconvolver(n_dims=3, start_mode='input').initialize()


def preprocess_slice(data,
                     psf,
                     chunk_xy,
                     deconv_iters,
                     deconv_depth_psf_multiplier,
                     rounds,
                     channels,
                     tophat_selem=None,
                     filter_sigma=None):
    data_slice = data.sel(round=rounds, channel=channels)
    data_preprocess = preprocess(data_slice,
                                 psf,
                                 chunk_xy,
                                 deconv_iters,
                                 deconv_depth_psf_multiplier,
                                 tophat_selem=tophat_selem,
                                 filter_sigma=filter_sigma)
    return data_preprocess.combine_first(data)


def preprocess(data, psf, chunk_xy, deconv_iters, deconv_depth_psf_multiplier, tophat_selem=None, filter_sigma=None):
    """Apply background filtering and run deconvolution on a dask.array.

    Args:
      data: xarray.DataArray with dimensions: round, channel, z, y, x.
      psfs: xarray.DataArray with dimensions: channel, z, y, x.
      chunk_xy: The size in x and y to make chunks for parallelization (size constrained by GPU memory)
      deconv_iters: Number of iterations to perform of the Richardson-Lucy deconvolution step.
      deconv_depth_psf_multiplier: Number of PSF widths to include around a chunk's edges during deconvolution.
      tophat_selem: numpy.array 3d structuring element of the top-hat transform used in background estimation.
      filter_sigma: Size of the Gaussian fiter to run on background estimate post-top-hat transform.

    Returns:
      dask.array shaped like `data`
    """
    if data.sizes['channel'] != psf.sizes['wavelength_nm']:
        raise ValueError('PSF wavelength size does not match data channel size\n%s\n%s' %
                         (data.coords['channel'], psf.coords['wavelength_nm']))

    # Rechunk data so that each round-channel is processed independently.  The psf is also
    # chunked by channel, so that the map_overlap will broadcast it across all rounds.
    data = data.chunk({'round': 1, 'channel': 1, 'z': -1, 'y': chunk_xy, 'x': chunk_xy})
    psf = psf.chunk({'wavelength_nm': 1, 'z': -1, 'y': -1, 'x': -1})

    # The deconvolution is an iterative algorithm using a PSF, which means a pixel
    # near a chunk edge can be affected by pixels many PSF-widths away.  The user must
    # empirically set this multiplier based on their data and PSF size.
    depth_y = int(psf.sizes['y'] * deconv_depth_psf_multiplier)
    depth_x = int(psf.sizes['x'] * deconv_depth_psf_multiplier)

    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_y = max(depth_y, tophat_selem.shape[1])
        depth_x = max(depth_x, tophat_selem.shape[2])

    if filter_sigma is not None:
        depth_y = max(depth_y, filter_sigma)
        depth_x = max(depth_x, filter_sigma)

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.  To use the dask algorithm,
    # verify the dimensions are in the correct order.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    assert psf.dims == ('wavelength_nm', 'z', 'y', 'x')
    result = utils.map_overlap_multi(func=preprocess_chunk,
                                     arr=data.data,
                                     aux=psf.data,
                                     depth=(0, 0, 0, depth_y, depth_x),
                                     boundary='reflect',
                                     dtype=data.dtype,
                                     deconv_iters=deconv_iters,
                                     tophat_selem=tophat_selem,
                                     filter_sigma=filter_sigma)
    return xr.DataArray(result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)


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
        chunk_to_deconv = signal_filter(chunk, tophat_selem, filter_sigma)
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
