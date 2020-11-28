"""Library for doing background removal and deconvolution on parallel chunks."""
import logging

from lmfit import models
import numpy as np
from scipy import stats
import xarray as xr

from starmap import deconvolution
from starmap import random_utils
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

    # Hardcoding to chunks of size 256.
    # TODO: get more intelligent about how big our chunking should be.
    # With ~300 z-slices and a PSF 32x96x96 with multiplier of 1.3 (depth=124), xy chunking of 256
    # takes up 12GB on GPU.
    desired_chunk = 256

    # data_da = data_da.rechunk({3: desired_chunk, 4: desired_chunk}, balance=True)
    # TODO: Use rechunking on previous line and get rid of the monstrosity below.
    # https://github.com/dask/dask/pull/6708).
    # Start of rechunking monstrosity.
    def new_chunk(size, desired_chunk):
        extra = size % desired_chunk
        if extra == 0:
            return desired_chunk
        num = 1 + size // desired_chunk
        return int(np.ceil(size / num))

    desired_chunk = 256
    chunks = {dim: new_chunk(data_da.shape[dim], desired_chunk) for dim in [3, 4]}
    data_da = data_da.rechunk(chunks, balance=True)
    # End of rechunking monstrosity.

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
    return xr.DataArray(result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)


def preprocess_chunk(chunk, psf, deconv_iters, tophat_selem, filter_sigma, bg_subtract, block_info=None):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk.squeeze(axis=(0, 1)), dtype=np.float)

    if bg_subtract is not None:
        if not isinstance(bg_subtract, bool):
            chunk_cp = cp.clip(chunk_cp - bg_subtract, 0)
        elif bg_subtract:
            seed = random_utils.info2seed(block_info, 'preprocess')
            bg_est = estimate_bg(chunk, seed)
            chunk_cp = cp.clip(chunk_cp - bg_est, 0)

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


def estimate_bg(chunk, seed):
    """Estimate background model as Gaussian baseline with small linear right-tail."""
    random_state = np.random.RandomState(seed)  # pylint: disable=no-member
    sample = random_state.choice(chunk, 10_000)  # 10k samples is enough stats
    median = np.median(sample)
    mad = stats.median_abs_deviation(sample, scale='normal')

    lower = int(median - 6 * mad)
    lower = max(lower, 50)
    upper = int(median + 6 * mad)
    upper = min(upper, 300)

    data_cut = sample[(sample >= lower) & (sample < upper)]

    hist = np.histogram(data_cut, bins=upper - lower, range=(lower, upper))

    data_binned = hist[0]
    data_coords = hist[1][:-1]

    # TODO: Do a Poisson fit?
    signal_model = models.GaussianModel(prefix='gaus_')

    # StepModel is a soft step function that turns on a linear model for the right-tail.
    # This is especially useful for non-dots (e.g. stains like RNA or DAPI)
    bg_model = models.LinearModel(prefix='bg_') * models.StepModel(prefix='step_', form='logistic')
    model = signal_model + bg_model

    params = model.make_params()

    # Set reasonable Gaussian starting parameters.
    params['gaus_amplitude'].set(value=10_000)
    params['gaus_amplitude'].set(min=500)
    params['gaus_center'].set(value=median)
    params['gaus_sigma'].set(value=mad)

    # Step function occurs at middle of Gaussian and does not change height.
    params['step_center'].set(expr='gaus_center')
    params['step_amplitude'].set(vary=False)
    params['step_sigma'].set(min=0)  # Function is step-up.

    # Start background as non-existant
    params['bg_intercept'].set(value=0)
    params['bg_slope'].set(value=0)

    result = model.fit(data_binned, params, x=data_coords)
    center = result['gaus_center'].value

    # TODO: handle bad fits better
    if result.redchi > 400:
        return median
    return center
