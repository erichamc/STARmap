"""Segment a binary detection image into individual objects."""

import dask.array as da
import mahotas
import numpy as np
import xarray as xr
from scipy import ndimage
from skimage import feature, segmentation
from starmap import segmentation_utils


def segment_heurestic(data, mask, segment_filter_size, segment_gaussian_sigma, maxima_method, maxima_footprint,
                      watershed_metric, watershed_connectivity, depth, **unused_kwargs):
    """Find and label maxima, and then run watershed to segment data within a detection mask.
    Parameters
    ----------
    data : array of shape (z, y, x)
        Image used for detection of maxima and running watershed
    mask : boolean array with same shape as `data`
        Mask with true pixels specifying the region which to segment
    segment_filter_size : scalar or sequence of size `data.ndim`
        Median filter size used for pre-processing.  If scalar, the same value is applied in all dimensions.
    segment_gaussian_sigma : scalar or sequence of size `data.ndim`
        Gaussian filter sigma used for pre-processing.  If scalar, the same value is applied in all dimensions.
    maxima_method : str, either 'region_max' or 'local_max'
        Method used in determining maxima.  'region_max' runs slower as it takes whole object
        into account.  See `mahotas.regmax`.
    maxima_   footprint : scalar or boolean array with same dims as `data`
        Structuring element to define a local region during maxima finding.
    watershed_metric: str, either 'data' or 'distance'
        Metric to use in forming watershed basins.  'data' means raw data, 'distance' means distance to area boundary.
    watershed_connectivity : positive integer tuple of size 3
        The (z, y, x) radii of ellipsoid footprint for watershed.
    depth : int or tuple of int with length 3 or dictionary from dimension to int
        Number of neighboring pixels to include when computaions on individual chunks
    """
    allowed_methods = ('region_max', 'local_max')
    if maxima_method not in allowed_methods:
        raise ValueError('Unknown maxima_method for segmentation: %s (allowed: %s)' % (maxima_method, allowed_methods))

    allowed_metrics = ('distance', 'data')
    if watershed_metric not in allowed_metrics:
        raise ValueError('Do not understand watershed_metric: %s (allowed: %s)' % (watershed_metric, allowed_metrics))

    data_arr = da.asarray(data)
    mask_arr = da.asarray(mask)
    assert data_arr.shape == mask_arr.shape

    if isinstance(maxima_footprint, list):
        maxima_footprint = np.asarray(maxima_footprint)
    if isinstance(watershed_connectivity, list):
        watershed_connectivity = np.asarray(watershed_connectivity)

    segments = da.map_overlap(segment_chunk,
                              data_arr,
                              mask_arr,
                              depth=depth,
                              boundary='reflect',
                              trim=False,
                              dtype=np.int64,
                              segment_filter_size=segment_filter_size,
                              segment_gaussian_sigma=segment_gaussian_sigma,
                              maxima_method=maxima_method,
                              maxima_footprint=maxima_footprint,
                              watershed_metric=watershed_metric,
                              watershed_connectivity=watershed_connectivity,
                              orig_depth=depth)

    segments = segmentation_utils.merge_segments(segments, depth, boundary='reflect')

    if isinstance(data, xr.DataArray):
        segments = xr.DataArray(segments, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)
        if 'processing' not in segments.attrs:
            segments.attrs['processing'] = []
        segments.attrs['processing'].append({
            'name': 'segment',
            'segment_filter_size': segment_filter_size,
            'segment_gaussian_sigma': segment_gaussian_sigma,
            'maxima_method': maxima_method,
            'maxima_footprint': np.array(maxima_footprint).tolist(),
            'watershed_metric': watershed_metric,
            'watershed_connectivity': np.array(maxima_footprint).tolist(),
        })
    if isinstance(data, np.ndarray):
        segments = segments.compute()

    return segments


def segment_chunk(chunk,
                  mask,
                  segment_filter_size,
                  segment_gaussian_sigma,
                  maxima_method,
                  maxima_footprint,
                  watershed_metric,
                  watershed_connectivity,
                  orig_depth,
                  block_info=None):
    """Run watershed algorithm within mask after finding local maxima."""
    if segment_filter_size:
        chunk = ndimage.median_filter(chunk, size=segment_filter_size)

    if segment_gaussian_sigma:
        chunk = ndimage.gaussian_filter(chunk, sigma=segment_gaussian_sigma)

    if maxima_method == 'region_max':
        # Mahotas is slow since it is not fully local, and it is calculating outside of the mask.
        maxima = mahotas.regmax(chunk, Bc=maxima_footprint)
        maxima = np.where(mask, maxima, 0)
    elif maxima_method == 'local_max':
        maxima_idx = feature.peak_local_max(chunk, footprint=maxima_footprint, labels=mask)
        maxima = np.zeros_like(chunk, dtype=bool)
        maxima[tuple(maxima_idx.T)] = True
    else:
        raise ValueError('Unknown maxima finding method: %s' % maxima_method)

    # TODO: Make this structure a parameter
    labelled_maxima, _ = ndimage.label(maxima, structure=np.ones([3] * len(chunk.shape)))

    if watershed_metric == 'distance':
        metric = ndimage.distance_transform_edt(mask)
    elif watershed_metric == 'data':
        metric = chunk
    else:
        raise ValueError('Unknown watershed metric: %s' % watershed_metric)

    segments = np.zeros_like(labelled_maxima, dtype=np.int64)

    object_labels, _ = ndimage.label(mask)
    object_slices = ndimage.find_objects(object_labels)

    for oslice in object_slices:
        shed = segmentation.watershed(-metric[oslice],
                                      markers=labelled_maxima[oslice],
                                      connectivity=watershed_connectivity,
                                      mask=mask[oslice])
        segments[oslice] = np.where(shed > 0, shed, segments[oslice])

    segmentation_utils.remove_oob_and_offset(segments, orig_depth, block_info)  # Modifies in-place
    return segments
