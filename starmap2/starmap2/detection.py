"""Module used for detecting connected regions of high intensity."""

import numpy as np
from scipy import ndimage
from scipy import stats
from skimage import exposure
from skimage import filters
from skimage import morphology
import xarray as xr


# TODO: Require all multi-dim parameters to be dicts with keys equal to dimension names.
def detect(arr, filter_size, gaussian_sigma, clip_sigma, hysteresis_sigma, fill_volume, depth):
    """Applies preprocessing filters, threshold-based detection, and post-process hole-filling.

    Parameters
    ----------
    arr : xarray.DataArray with dims (z, y, x)
        Data to be processed for contiguous regions
    filter_size : scalar or sequence of size `data.ndim`
        Median filter size used for pre-processing.  If scalar, the same value is applied in all dimensions.
    gaussian_sigma : scalar or sequence of size `data.ndim`
        Gaussian filter sigma used for pre-processing.  If scalar, the same value is applied in all dimensions.
    clip_sigma : tuple of size 2
        The (lower, upper) bounds, in terms of #sigma, of clipping used to determine local mean.
    hysteresis_sigma : tuple of size 2
        The (lower, upper) bounds, in terms of #sigma, used to apply a hysteresis thresholding.
    fill_volume : scalar
        The maximum volume, in pixels, of a contiguous hold that will be filled in post-processing.
    depth : scalar or dictionary with keys in `arr.coords`
        Depth of neighboring chunks used when doing thresholding and hole-filling.
    """
    required_dims = ('z', 'y', 'x')
    assert arr.dims == required_dims, 'Array dims are %s' % (arr.dims, )

    result = arr.data.map_overlap(detect_chunk,
                                  depth=depth,
                                  dtype=arr.dtype,
                                  boundary='reflect',
                                  filter_size=filter_size,
                                  gaussian_sigma=gaussian_sigma,
                                  clip_sigma=clip_sigma,
                                  hysteresis_sigma=hysteresis_sigma,
                                  fill_volume=fill_volume)
    return xr.DataArray(result, coords=arr.coords, name=arr.name, attrs=arr.attrs)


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
        morphology.remove_small_holes(data, fill_volume, in_place=True)

    return data
