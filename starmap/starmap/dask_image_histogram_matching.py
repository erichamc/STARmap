import dask
import dask.array as da
import numpy as np

from dask.array import reductions


def _match_cumulative_cdf(source, template):
    """
    Return modified source array so that the cumulative density function of
    its values matches the cumulative density function of the template.
    """
    # Only these types are allowed, since some intermediate memory storage
    # scales as the number of unique values in the range of the dtype.
    allowed_dtypes = (np.uint8, np.uint16, np.int8, np.int16)

    if source.dtype not in allowed_dtypes:
        raise ValueError('_match_cumulative_cdf does not support input data '
                         'of type %s.  Please consider converting your data '
                         'to one of the following types: %s' % (source.dtype, allowed_dtypes))

    if template.dtype not in allowed_dtypes:
        raise ValueError('_match_cumulative_cdf does not support input data '
                         'of type %s.  Please consider converting your data '
                         'to one of the following types: %s' % (template.dtype, allowed_dtypes))
    src_counts = unique_counts(source)
    tmpl_counts = unique_counts(template)

    src_unique_indices = source.map_blocks(replace, src_counts=src_counts, dtype=np.intp)

    interp_a_values = dask.delayed(interp)(src_counts, source.size, tmpl_counts, template.size)
    interp_a_values = da.from_delayed(interp_a_values, dtype=np.float, shape=(np.nan, ))
    interp_a_values = interp_a_values.astype(source.dtype)

    result = src_unique_indices.map_blocks(lookup, values=interp_a_values, dtype=source.dtype)
    return result.reshape(source.shape)


def unique_counts(arr):
    arr = arr.ravel()
    info = np.iinfo(arr.dtype)
    span = info.max - info.min + 1
    meta = np.zeros(span, dtype=np.intp)
    result = reductions.reduction(arr, unique_chunk, unique_agg, dtype=np.intp, concatenate=False, meta=meta)
    return result


def unique_chunk(chunk, axis=None, keepdims=None):
    info = np.iinfo(chunk.dtype)
    span = info.max - info.min + 1
    arr = np.zeros(span, dtype=np.intp)
    values, counts = np.unique(chunk, return_counts=True)
    arr[values - info.min] = counts
    return arr


def unique_agg(chunk, axis=None, keepdims=None):
    if isinstance(chunk, list):
        return np.sum(chunk, axis=0)
    return chunk


def replace(chunk, src_counts):
    result = np.zeros(chunk.shape, np.intp)
    if chunk.size == 0:
        return result
    info = np.iinfo(chunk.dtype)
    src_indices = np.flatnonzero(src_counts)
    for idx, value in enumerate(src_indices):
        result[chunk == (value + info.min)] = idx
    return result


def interp(src_counts_span, source_size, tmpl_counts_span, template_size):
    src_counts = src_counts_span[src_counts_span != 0]
    src_quantiles = np.cumsum(src_counts) / source_size

    tmpl_counts = tmpl_counts_span[tmpl_counts_span != 0]
    tmpl_quantiles = np.cumsum(tmpl_counts) / template_size

    tmpl_values = np.flatnonzero(tmpl_counts_span)

    return np.interp(src_quantiles, tmpl_quantiles, tmpl_values)


def lookup(chunk, values):
    info = np.iinfo(values.dtype)
    return values[chunk] + info.min


def match_histograms(image, reference, *, multichannel=False):
    """Adjust an image so that its cumulative histogram matches that of another.
    This is a port of the scikit-image v0.17.2 exposure.match_histograms function.
    https://github.com/scikit-image/scikit-image/blob/08fe9facb5f98cb498fb20b522cd192b5595166c/skimage/exposure/histogram_matching.py  # noqa
    Original skimage documentation:
    The adjustment is applied separately for each channel.
    Parameters
    ----------
    image : ndarray
        Input image. Can be gray-scale or in color.
    reference : ndarray
        Image to match histogram of. Must have the same number of channels as
        image.
    multichannel : bool, optional
        Apply the matching separately for each channel.
    Returns
    -------
    matched : ndarray
        Transformed input image.
    Raises
    ------
    ValueError
        Thrown when the number of channels in the input image and the reference
        differ.
    References
    ----------
    .. [1] http://paulbourke.net/miscellaneous/equalisation/
    """
    if image.ndim != reference.ndim:
        raise ValueError('Image and reference must have the same number ' 'of channels.')

    if multichannel:
        if image.shape[-1] != reference.shape[-1]:
            raise ValueError('Number of channels in the input image and ' 'reference image must match!')

        matched = []
        for channel in range(image.shape[-1]):
            matched_channel = _match_cumulative_cdf(image[..., channel], reference[..., channel])
            matched.append(matched_channel)
        matched = da.stack(matched, axis=-1)
    else:
        matched = _match_cumulative_cdf(image, reference)

    return matched
