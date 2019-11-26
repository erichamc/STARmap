"""Library for segmenting cell bodies after initial nuclei segmentation."""

import logging

import dask.array as da
from dask_image import ndmorph
import numpy as np
from skimage import draw
from skimage import morphology


class CellBodySegmentationError(Exception):
    """Error occurred while running cell body segmentation."""


def run(nuclei_labels, voxel_size_nm, params):
    """Segment cell bodies surrounding nuclei.

    Args:
      nuclei_labels: integer ndarray representing a labelled image.  A nucleus consistes of a
                     set of pixels with the same value.
      voxel_size_nm: ndarray of shape=(3,) containing voxel resolution in nm
      params: dictionary of parameter values:
          cell_body_segmentation_method
          cell_body_segmentation_dilation_size
    """
    method = params['cell_body_segmentation_method']
    if method == 'constant_dilation':
        dilation = params['cell_body_segmentation_dilation_size_nm']
        dilation = dilation / voxel_size_nm
        footprint = draw.ellipsoid(*dilation)
        footprint = footprint[1:-1, 1:-1, 1:-1]  # Get rid of zero padding that skimage.draw includes
        return constant_dilation(nuclei_labels, footprint)

    raise CellBodySegmentationError('Cannot segment cell bodies with method %s' % method)


def constant_dilation(nuclei_labels, footprint):
    """Dilate labels image to determined the cell body.  Overlapping regions are assigned to nearest nucleus."""
    logging.info('Detecting cell bodies with constant dilation footprint')

    # Use a watershed to partition entire space, assigning pixels to nearest label.
    # Because surface is flat, compactness parameter essentially assigns pixels to the nearest label.
    # Without a compactness parameter, region shapes can be arbitrary on a flat surface.
    # On a constant surface, any non-zero value will have essentially the same effect.
    surface = np.zeros(nuclei_labels.shape, dtype=np.uint8)
    shed = morphology.watershed(surface, markers=nuclei_labels, connectivity=footprint, compactness=1)

    # Use dask array to parallelize following computations
    shed = da.from_array(shed, chunks=512)

    # Compute a cell mask as the binary dilation of a nuclei mask.  Note that
    # this loses all label information.
    nuclei_mask = da.from_array(nuclei_labels > 0, chunks=512)
    cell_mask = ndmorph.binary_dilation(nuclei_mask, structure=footprint)

    # Recover labels for cell bodies (non-nucleus cell mask) from the watershed.
    return da.where(cell_mask & ~nuclei_mask, shed, 0).compute()
