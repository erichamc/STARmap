"""Library for doing background removal and deconvolution on parallel chunks."""
# pylint: disable=import-outside-toplevel
import logging

import numpy as np
import xarray as xr

from starmap import deconvolution
from starmap import utils

logger = logging.getLogger(__name__)


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


def preprocess(data, deconv_psf, deconv_depth_psf_multiplier, deconv_iters, tophat_selem, filter_sigma, bg_subtract):
    """Apply background filtering and run deconvolution on a dask.array.

    Parameters
    ----------
    data : xarray.DataArray with dimensions: round, channel, z, y, x.
        Data to filter and deconvolve.  The number of channels must equal the number of wavelengths in `deconv_psf`.
    deconv_psf : xarray.DataArray with dimensions: channel, z, y, x.
        Data for deconvolve multi-channel data.  The number of wavelengths must equal the number of channels in `data`.
    deconv_depth_psf_multiplier : int
        Number of PSF widths to include around a chunk's edges during deconvolution.
    deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.
    tophat_selem : 3d numpy.array
        Structuring element of the top-hat transform used in background estimation.
    filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate post-top-hat transform.
    bg_subtract: float
        Number to subtract from the image.  Used for camera noise.

    Returns
    -------
    data_preprocessed: xarray.DataArray shaped like `data`
    """

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.  To use the dask algorithm,
    # verify the dimensions are in the correct order.
    assert data.dims == ('round', 'channel', 'z', 'y', 'x')

    # Rechunk data so that each round-channel is processed independently.  The psf is also
    # chunked by channel, so that the map_overlap will broadcast it across all rounds.
    data = data.chunk({'round': 1, 'channel': 1})

    if deconv_psf is not None:
        assert deconv_psf.dims == ('channel', 'z', 'y', 'x')
        if data.sizes['channel'] != deconv_psf.sizes['channel']:
            raise ValueError('PSF wavelength size does not match data channel size\n%s\n%s' %
                             (data.coords['channel'], deconv_psf.coords['channel']))
        psf = deconv_psf.chunk({'channel': 1, 'z': -1, 'y': -1, 'x': -1})

        # The deconvolution is an iterative algorithm using a PSF, which means a pixel
        # near a chunk edge can be affected by pixels many PSF-widths away.  The user must
        # empirically set this multiplier based on their data and PSF size.
        depth_y = int(psf.sizes['y'] * deconv_depth_psf_multiplier)
        depth_x = int(psf.sizes['x'] * deconv_depth_psf_multiplier)
    else:
        psf = None
        depth_y = 0
        depth_x = 0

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

    depth = (0, 0, 0, depth_y, depth_x)
    logger.info('preprocessing depth is set to %s', depth)

    data_da = data.data
    orig_chunks = data_da.chunks
    data_da = utils.da_rechunk_for_depth(data_da, depth)

    result = utils.map_overlap_multi(func=preprocess_chunk,
                                     arr=data_da,
                                     aux=psf.data if psf is not None else None,
                                     depth=depth,
                                     boundary='reflect',
                                     dtype=data.dtype,
                                     deconv_iters=deconv_iters,
                                     tophat_selem=tophat_selem,
                                     filter_sigma=filter_sigma,
                                     bg_subtract=bg_subtract)
    result = result.rechunk(orig_chunks)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


def preprocess_chunk(chunk, psf, deconv_iters, tophat_selem, filter_sigma, bg_subtract):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk.squeeze(axis=(0, 1)), dtype=np.float)

    if bg_subtract is not None:
        chunk_cp = cp.clip(chunk_cp - bg_subtract, 0)

    if tophat_selem is not None:
        chunk_cp = signal_filter(chunk_cp, tophat_selem, filter_sigma)

    if psf is not None:
        psf_cp = cp.asarray(psf.squeeze(axis=0), dtype=np.float)
        chunk_cp = deconvolution.deconvolve(chunk_cp, psf_cp, deconv_iters)

    chunk_cp = chunk_cp[None, None].astype(chunk.dtype)  # Add back in the round and channel dimensions.
    return cp.asnumpy(chunk_cp)


def signal_filter(chunk, tophat_selem, filter_sigma=None):
    """Remove background, using a top-hat transform followed by a Gaussian filter for background estimation.

    Tophat background is an erosion followed by a dilation.

    Runs on GPU via cupy.

    If the structuring elements is small, it can leave jagged edges, so an optional Gaussian blur
    can be applied to the background estimate.
    """
    import cupy as cp
    from cupyimg.scipy import ndimage
    img = ndimage.grey_erosion(chunk, footprint=tophat_selem)
    img = ndimage.grey_dilation(img, footprint=tophat_selem)
    if filter_sigma:
        img = ndimage.gaussian_filter(img, sigma=filter_sigma)
    cp.subtract(chunk, img, out=img)
    return img
