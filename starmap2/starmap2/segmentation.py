"""Segments detected regions in an image."""

import dask.array as da
import mahotas
import numpy as np
import xarray as xr
from dask_image import ndfilters
from scipy import ndimage
from skimage import feature, segmentation


def segment(data, mask, segment_filter_size, segment_gaussian_sigma, maxima_method, maxima_footprint, watershed_metric,
            watershed_connectivity):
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
    footprint : scalar or boolean array with same dims as `data`
        Structuring element to define a local region during maxima finding.
    watershed_connectivity : scalar or boolean array with same dims as `data`
        Structuring element to define neighors during watershed.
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

    orig_chunks = data_arr.chunks
    data_arr = data_arr.rechunk((-1, 2048, 2048))
    mask_arr = mask_arr.rechunk((-1, 2048, 2048))

    segments = da.map_blocks(segment_chunk,
                             data_arr,
                             mask_arr,
                             dtype=np.int,
                             segment_filter_size=segment_filter_size,
                             segment_gaussian_sigma=segment_gaussian_sigma,
                             maxima_method=maxima_method,
                             maxima_footprint=maxima_footprint,
                             watershed_metric=watershed_metric,
                             watershed_connectivity=watershed_connectivity)

    segments = segments.rechunk(orig_chunks)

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
            'watershed_connectivity': np.array(watershed_connectivity).tolist(),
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
        maxima = feature.peak_local_max(chunk, indices=False, footprint=maxima_footprint, labels=mask)
    else:
        raise ValueError('Unknown maxima finding method: %s' % maxima_method)

    # TODO: Make this structure a parameter
    labelled_maxima, num_features = ndimage.label(maxima, structure=np.ones([3] * len(chunk.shape)))
    if num_features >= (1 << 32):
        raise ValueError('More than 2^32 features per chunk -- labels will overlap')

    label_offset = 0
    if block_info is not None:
        num = block_info[None]['num-chunks']
        loc = block_info[None]['chunk-location']
        label_offset = np.ravel_multi_index(loc, num)
        label_offset = label_offset << 32

    if watershed_metric == 'distance':
        metric = ndimage.distance_transform_edt(mask)
    elif watershed_metric == 'data':
        metric = chunk

    segments = np.zeros_like(labelled_maxima, dtype=np.int64)

    object_slices = ndimage.find_objects(mask)
    for oslice in object_slices:
        shed = segmentation.watershed(-metric[oslice],
                                      markers=labelled_maxima[oslice],
                                      connectivity=watershed_connectivity,
                                      mask=mask[oslice])
        shed = shed.astype(np.int64)
        if label_offset > 0:
            segments[oslice] = np.where(shed > 0, shed + label_offset, 0)
        else:
            segments[oslice] = shed
    segments *= mask  # TODO: This may not be necessary.
    return segments


def constant_dilation(nucleus_labels, footprint, iterations=1):
    """Dilate a labelled nuclei image to determined the cell body.

    Parameters
    ----------
    nucleus_labels : n-d integer array
        Labelled regions of detected nuclei
    footprint : boolean-like of same dimension as `labels`
        Small patch denoting region to dilated a pixel during each round of dilation.
    iterations : int
        Number of rounds of dilation to apply to labels

    Returns
    -------
    cell_body_labels: array like `nucleus_labels`
        Cell-bodies labelled as areas around nuclei regions.
    """
    labels = da.asarray(nucleus_labels)

    # Determine the nuclei mask from the original data.
    labels_mask = labels != 0

    dtype_max = np.iinfo(labels.dtype).max
    for _ in range(iterations):
        # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
        labels_max = ndfilters.maximum_filter(labels, footprint=footprint)

        # Create a corresponding image where the minimum label "wins" in contested regions.
        labels_min = da.where(labels == 0, dtype_max, labels)  # Make all unlabelled (label=0) regions the maximum
        labels_min = ndfilters.minimum_filter(labels_min, footprint=footprint)

        # Find regions where max & min agree.  This are where the regions between labels are correct.
        # If there is disagreement, go with the value from the original chunk OR the maximum label value wins.
        labels_fall_back = da.where(labels == 0, labels_max, labels)
        labels = da.where(labels_max == labels_min, labels_max, labels_fall_back)

    # Zero out the regions of the original labels (nuclei), leaving only the cell body.
    segments = da.where(labels_mask, 0, labels)

    if isinstance(nucleus_labels, xr.DataArray):
        segments = xr.DataArray(segments,
                                dims=nucleus_labels.dims,
                                coords=nucleus_labels.coords,
                                name=nucleus_labels.name,
                                attrs=nucleus_labels.attrs)
        if 'processing' not in segments.attrs:
            segments.attrs['processing'] = []
        segments.attrs['processing'].append({
            'name': 'constant_dilation',
            'footprint': np.array(footprint).tolist(),
            'iterations': iterations
        })
    elif isinstance(nucleus_labels, np.ndarray):
        segments = segments.compute()
    return segments
