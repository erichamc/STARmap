"""Library for segmenting cell bodies after initial nuclei segmentation."""

import logging

import dask.array as da
from scipy.ndimage import filters
import numpy as np


class CellBodySegmentationError(Exception):
    """Error occurred while running cell body segmentation."""


def run(nuclei_labels, params):
    """Segment cell bodies surrounding nuclei.

    Args:
      nuclei_labels: integer ndarray representing a labelled image.  A nucleus consistes of a
                     set of pixels with the same value.
      params: dictionary of parameter values:
          cell_body_segmentation_method
          cell_body_segmentation_dilation_size_xy
          cell_body_segmentation_dilation_size_z
          cell_body_segmentation_dilation_iterations
    """
    method = params['cell_body_segmentation_method']
    if method == 'constant_dilation':
        dilation_xy = params['cell_body_segmentation_dilation_size_xy']
        dilation_z = params['cell_body_segmentation_dilation_size_z']
        num_iterations = params['cell_body_segmentation_dilation_iterations']

        # Footprint is a 3-d cross shape, with size given by dilation parameters
        footprint_shape = 1 + 2 * np.array([dilation_z, dilation_xy, dilation_xy])
        footprint = np.zeros(footprint_shape, dtype=np.bool)
        footprint[1 + footprint_shape[0] // 2, :, :] = True
        footprint[:, 1 + footprint_shape[1] // 2, :] = True
        footprint[:, :, 1 + footprint_shape[2] // 2] = True

        return constant_dilation(nuclei_labels, footprint, num_iterations)

    raise CellBodySegmentationError('Cannot segment cell bodies with method %s' % method)


def constant_dilation(nuclei_labels, footprint, num_iterations=1, chunks=512):
    """Dilate a labelled segmentation image to determined the cell body."""
    logging.info('Detecting cell bodies with constant dilation footprint')

    def process_chunk(labels_chunk):
        """Expand."""
        # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
        labels_max = filters.maximum_filter(labels_chunk, footprint=footprint)

        # Create a corresponding image where the minimum label "wins" in contested regions.
        dtype_max = np.iinfo(labels_chunk.dtype).max
        labels_min = np.where(labels_chunk == 0, dtype_max, labels_chunk)  # Change background to max value
        labels_min = filters.minimum_filter(labels_min, footprint=footprint)

        # Find regions where max & min agree.  This are where the regions between labels are correct.
        # If there is disagreement, go with the value from the original chunk OR the maximum label value wins.
        labels_fall_back = np.where(labels_chunk == 0, labels_max, labels_chunk)
        return np.where(labels_max == labels_min, labels_max, labels_fall_back)

    depth = tuple(num_iterations * (np.array(footprint.shape) // 2))

    labels_arr = da.from_array(nuclei_labels, chunks=chunks)
    labels_mask_arr = labels_arr != 0

    for _ in range(num_iterations):
        labels_arr = labels_arr.map_overlap(process_chunk, depth=depth, dtype=labels_arr.dtype)

    # Now, zero out the regions of the original labels (nuclei), leaving only the cell body.
    cell_body_labels_arr = da.where(labels_mask_arr, 0, labels_arr)

    return cell_body_labels_arr.compute()
