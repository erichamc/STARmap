"""Library for doing background removal and deconvolution on parallel chunks."""
import cupy as cp
from cupyx.scipy import fft
from cupyimg.scipy import ndimage
import numpy as np
import xarray as xr

from starmap import utils


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


def preprocess(data, deconv_psf, deconv_depth_psf_multiplier, deconv_iters, tophat_selem, filter_sigma):
    """Apply background filtering and run deconvolution on a dask.array.

    Parameters
    ----------
      data : xarray.DataArray with dimensions: round, channel, z, y, x.
        Data to filter and deconvolve.  The number of channels must equal the number of wavelengths in `deconv_psf`.
      deconv_psf : xarray.DataArray with dimensions: wavelength_nm, z, y, x.
        Data for deconvolve multi-channel data.  The number of wavelengths must equal the number of channels in `data`.
      deconv_depth_psf_multiplier : int
        Number of PSF widths to include around a chunk's edges during deconvolution.
      deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.
      tophat_selem : 3d numpy.array
        Structuring element of the top-hat transform used in background estimation.
      filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate post-top-hat transform.

    -------
      data_preprocessed: xarray.DataArray shaped like `data`
    """
    if data.sizes['channel'] != deconv_psf.sizes['wavelength_nm']:
        raise ValueError('PSF wavelength size does not match data channel size\n%s\n%s' %
                         (data.coords['channel'], deconv_psf.coords['wavelength_nm']))

    # Rechunk data so that each round-channel is processed independently.  The psf is also
    # chunked by channel, so that the map_overlap will broadcast it across all rounds.
    data = data.chunk({'round': 1, 'channel': 1})
    psf = deconv_psf.chunk({'wavelength_nm': 1, 'z': -1, 'y': -1, 'x': -1})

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
        if isinstance(filter_sigma, int):
            depth_y = max(depth_y, filter_sigma)
            depth_x = max(depth_x, filter_sigma)
        else:
            depth_y = max(depth_y, filter_sigma[1])
            depth_x = max(depth_x, filter_sigma[2])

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
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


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
    chunk_cp = cp.asarray(chunk.squeeze(axis=(0, 1)), dtype=np.float)
    psf_cp = cp.asarray(psf.squeeze(axis=0), dtype=np.float)

    if tophat_selem is not None:
        chunk_to_deconv = signal_filter(chunk_cp, tophat_selem, filter_sigma)
    else:
        chunk_to_deconv = chunk_cp

    result = deconv(chunk_to_deconv, psf_cp, deconv_iters)
    result = result[None, None].astype(chunk.dtype)  # Add back in the round and channel dimensions.
    return cp.asnumpy(result)


def signal_filter(chunk, tophat_selem, filter_sigma=None):
    """Remove background, using a top-hat transform followed by a Gaussian filter for background estimation.

    Tophat background is an erosion followed by a dilation.

    Runs on GPU via cupy.

    If the structuring elements is small, it can leave jagged edges, so an optional Gaussian blur
    can be applied to the background estimate.
    """
    img = ndimage.grey_erosion(chunk, footprint=tophat_selem)
    img = ndimage.grey_dilation(img, footprint=tophat_selem)
    if filter_sigma:
        img = ndimage.gaussian_filter(img, sigma=filter_sigma)
    cp.subtract(chunk, img, out=img)
    return img


def deconv(data, psf, iters, epsilon=1e-6, clip_negative=True, start_constant=True):
    psf /= psf.sum()

    target_shape = pad_pow2(data.shape)
    data_padded = pad_around_center(data, target_shape, mode='reflect')
    kern_padded = pad_around_center(psf, target_shape)
    kern_padded = fft.ifftshift(kern_padded).astype(cp.complex64)

    kern_fft = fft.fftn(kern_padded)
    kern_fft_conj = cp.conj(kern_fft)

    if start_constant:
        decon = cp.full(data_padded.shape, 0.5)  # 0.5 seems arbitrary?
    else:
        decon = data_padded

    for _ in range(iters):
        conv1 = conv(decon, kern_fft)
        blur1 = data_padded / conv1
        if epsilon:
            blur1 = cp.where(conv1 < epsilon, cp.zeros_like(data_padded), blur1)
        conv2 = conv(blur1, kern_fft_conj)
        decon *= conv2
        if clip_negative:
            decon = cp.maximum(decon, 0.)

    return unpad_around_center(decon, data.shape)


def conv(data, kernel_fft):
    return cp.real(fft.ifftn(fft.fftn(data.astype(cp.complex64)) * kernel_fft))


def pad_pow2(shape):
    shape = np.array(shape, dtype=np.float)
    bases = np.ceil(np.log2(shape)).astype(np.int)
    return tuple(2**bases)


def pad_around_center(arr, target_shape, mode='constant'):
    arr_shape = np.asarray(arr.shape)
    target_shape = np.asarray(target_shape)

    lopad = (target_shape - arr_shape + 1) // 2
    hipad = target_shape - arr_shape - lopad
    padding = np.stack([lopad, hipad], axis=1)
    return cp.pad(arr, padding, mode=mode)


def unpad_around_center(arr, source_shape):
    begin = (np.array(arr.shape) - np.asarray(source_shape) + 1) // 2
    slices = tuple(slice(b, b + s) for b, s in zip(begin, source_shape))
    return arr[slices]
