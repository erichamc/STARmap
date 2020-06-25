"""Module used for detecting connected regions of high intensity."""

import dask.array as da
import numpy as np
from scipy import ndimage
from scipy import stats
from skimage import exposure
from skimage import filters
from skimage import morphology
import xarray as xr


class DetectionError(Exception):
    """Error occurred during nucleus detection."""


def detect_volume_slice(data, round_base, stain_base):
    round_select = (data.coords['round'] == round_base)
    channel_select = (data.coords['encoding'] == stain_base)
    data_detect_vol = data.where(round_select & channel_select, drop=True)

    # By default a `where` call returns float64, so we need to cast back to original dtype.
    data_detect_vol = data_detect_vol.astype(data.dtype)

    try:
        # Should select only one volume (i.e. round/channel combination)
        data_detect_vol = data_detect_vol.reset_index('volume').squeeze('volume')
    except IndexError:
        raise DetectionError('Detection volume is not present or not unique.')

    data_detect_vol.name = data.name
    data_detect_vol.attrs = data.attrs

    return data_detect_vol


# TODO: Require all multi-dim parameters to be dicts with keys equal to dimension names.
def detect(data, clip_sigma, hysteresis_sigma, depth, filter_size=None, gaussian_sigma=None, fill_volume=None):
    """Applies preprocessing filters, threshold-based detection, and post-process hole-filling.

    Parameters
    ----------
    data : xarray.DataArray
        Data in which to detect blobs
    clip_sigma : scalar tuple of size 2
        The (lower, upper) bounds, in terms of #sigma, of clipping used to determine local mean.
    hysteresis_sigma : scalr tuple of size 2
        The (lower, upper) bounds, in terms of #sigma, used to apply a hysteresis thresholding.
    depth : integer or scalar tuple of size `data.ndim`
        Depth of neighboring xy chunks used when doing thresholding and hole-filling.
    filter_size : scalar or sequence of size `data.ndim`
        Median filter size used for pre-processing.  If scalar, the same value is applied in all dimensions.
    gaussian_sigma : scalar or sequence of size `data.ndim`
        Gaussian filter sigma used for pre-processing.  If scalar, the same value is applied in all dimensions.
    fill_volume : integer
        The maximum volume, in pixels, of a contiguous hold that will be filled in post-processing.
    """
    arr = da.asarray(data)

    result = arr.map_overlap(detect_chunk,
                             depth=depth,
                             dtype=np.bool,
                             boundary='reflect',
                             filter_size=filter_size,
                             gaussian_sigma=gaussian_sigma,
                             clip_sigma=clip_sigma,
                             hysteresis_sigma=hysteresis_sigma,
                             fill_volume=fill_volume)

    if isinstance(data, xr.DataArray):
        result = xr.DataArray(result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)
        if 'processing' not in result.attrs:
            result.attrs['processing'] = []
        result.attrs['processing'].append({
            'name': 'detect',
            'clip_sigma': clip_sigma,
            'hysteresis_sigma': hysteresis_sigma,
            'depth': depth,
            'filter_size': filter_size,
            'gaussian_sigma': gaussian_sigma,
            'fill_volume': fill_volume
        })
    if isinstance(data, np.ndarray):
        result = result.compute()
    return result


def detect_chunk(chunk, filter_size, gaussian_sigma, clip_sigma, hysteresis_sigma, fill_volume):
    """Run detection on one chunk of an image.  See `detect`."""
    data = exposure.rescale_intensity(chunk.astype(np.float32))

    if filter_size is not None:
        data = ndimage.median_filter(data, size=filter_size)

    if gaussian_sigma is not None:
        data = ndimage.gaussian_filter(data, sigma=gaussian_sigma)

    _, clip_lo, clip_hi = stats.sigmaclip(data, *clip_sigma)
    bg_mean = (clip_lo + clip_hi) / 2
    bg_sigma = (clip_hi - clip_lo) / sum(clip_sigma)
    hysteresis_lo = bg_mean + hysteresis_sigma[0] * bg_sigma
    hysteresis_hi = bg_mean + hysteresis_sigma[1] * bg_sigma
    data = filters.apply_hysteresis_threshold(data, hysteresis_lo, hysteresis_hi)

    if fill_volume is not None:
        data = morphology.remove_small_holes(data, fill_volume, in_place=True)

    return data
