"""Segments detected regions in an image."""

import dask.array as da
from dask_image import ndmeasure
import mahotas
import numpy as np
from scipy import ndimage
from skimage import feature
from skimage import segmentation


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
    watershed_connectivity : scalar or boolean array swith same dims as `data`
        Structuring element to define neighors during watershed.
    """

    if maxima_method not in ('region_max', 'local_max'):
        raise ValueError('Unknown maxima_method for segmentation: %s' % maxima_method)

    # Note that this is not one giant map_blocks. The label operation cannot be done fully independently
    # on each chunk - it has to be pulled out in the middle in order to coordinate labels across the entire image
    maxima = da.map_blocks(find_maxima_chunk, data, mask, method=maxima_method, footprint=maxima_footprint)
    labelled_maxima, _ = ndmeasure.label(maxima, structure=np.ones([3] * len(data.shape)))
    segments = da.map_blocks(watershed_chunk, -data, labelled_maxima, mask, connectivity=watershed_connectivity)
    return segments * mask


def find_maxima_chunk(chunk, mask, method, footprint):
    """Find local maxima for determining markers (seeds) for segmentation algorithm."""
    if method == 'region_max':
        # Mahotas is slow since it is not fully local, and it is calculating outside of the mask.
        maxima = mahotas.regmax(chunk, Bc=footprint)
        maxima = np.where(mask, maxima, 0)
    elif method == 'local_max':
        maxima = feature.peak_local_max(chunk, indices=False, footprint=footprint, labels=mask)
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
