"""Segments detected regions in an image."""

import dask.array as da
import mahotas
import numpy as np
import xarray as xr
from dask_image import ndfilters, ndmeasure
from scipy import ndimage
from skimage import feature, segmentation


# TODO: Add overalap regions to handle chunk boundaries properly.
# TODO: Move to using xarray.
def segment(data, mask, maxima_method, maxima_footprint, watershed_connectivity):
    """Find and label maxima, and then run watershed to segment data within a detection mask.

    Parameters
    ----------
    data : array of shape (z, y, x)
        Image used for detection of maxima and running watershed
    mask : boolean array with same shape as `data`
        Mask with true pixels specifying the region which to segment
    maxima_method : str, either 'region_max' or 'local_max'
        Method used in determining maxima.  'region_max' runs slower as it takes whole object
        into account.  See `mahotas.regmax`.
    footprint : scalar or boolean array with same dims as `data`
        Structuring element to define a local region during maxima finding.
    watershed_connectivity : scalar or boolean array with same dims as `data`
        Structuring element to define neighors during watershed.
    """
    if maxima_method not in ('region_max', 'local_max'):
        raise ValueError('Unknown maxima_method for segmentation: %s' % maxima_method)

    data_arr = da.asarray(data)
    mask_arr = da.asarray(mask)

    # Note that this is not one giant map_blocks. The label operation cannot be done fully independently
    # on each chunk - it has to be pulled out in the middle in order to coordinate labels across the entire image
    maxima = da.map_blocks(find_maxima_chunk,
                           data_arr,
                           mask_arr,
                           method=maxima_method,
                           footprint=maxima_footprint,
                           dtype=np.bool)
    labelled_maxima, _ = ndmeasure.label(maxima, structure=np.ones([3] * len(data.shape)))
    segments = da.map_blocks(watershed_chunk,
                             -data_arr,
                             labelled_maxima,
                             mask,
                             connectivity=watershed_connectivity,
                             dtype=labelled_maxima.dtype)
    segments *= mask
    if isinstance(data, xr.DataArray):
        return xr.DataArray(segments, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)
    if isinstance(data, np.ndarray):
        return segments.compute()
    return segments


def find_maxima_chunk(chunk, mask, method, footprint):
    """Find local maxima for determining markers (seeds) for segmentation algorithm."""
    if method == 'region_max':
        # Mahotas is slow since it is not fully local, and it is calculating outside of the mask.
        maxima = mahotas.regmax(chunk, Bc=footprint)
        maxima = np.where(mask, maxima, 0)
    elif method == 'local_max':
        maxima = feature.peak_local_max(chunk, indices=False, footprint=footprint, labels=mask)
    else:
        raise ValueError('Unknown maxima finding method: %s' % method)
    return maxima


def watershed_chunk(surface_chunk, markers_chunk, mask_chunk, connectivity):
    """Run watershed algorithm in parallel on each object found in a chunk.

    Normal watershed algorithms run a single calculation over entire image.  This sparse
    watershed is adapted to run over images with few connected, compact regions, instead running
    a small calculation over each connected regions.
    """
    object_slices = ndimage.find_objects(mask_chunk)
    segments = np.zeros_like(markers_chunk)
    for oslice in object_slices:
        shed = segmentation.watershed(surface_chunk[oslice],
                                      markers=markers_chunk[oslice],
                                      connectivity=connectivity,
                                      mask=mask_chunk[oslice])
        segments[oslice] = shed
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
        return xr.DataArray(segments,
                            dims=nucleus_labels.dims,
                            coords=nucleus_labels.coords,
                            name=nucleus_labels.name,
                            attrs=nucleus_labels.attrs)
    elif isinstance(nucleus_labels, np.ndarray):
        return segments.compute()
    return segments
