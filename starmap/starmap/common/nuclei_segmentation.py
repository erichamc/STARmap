"""Library for segmenting nuclei after initial detection."""

import logging

import edt
import mahotas
import numpy as np
from scipy import ndimage
from skimage import feature, morphology


class NucleiSegmentationError(Exception):
    """Error that occurs during nuclei segmentatiion."""


def run(smoothed_data, detection_mask, voxel_size, params):
    """Run nuclei segmentation algorithm

    Args:
      smoothed_data: numpy array of smoothed data used to create detection mask
      detection_mask: masked area of where nuclei have been detected
      voxel_size: size of voxels, used for corrections for anisotropy
      params: dictionary of algorithm parameters:
        nuclei_segmentation_segmentation_method
        nuclei_segmentation_maxima_method
        nuclei_segmentation_metric
        nuclei_segmentation_footprint
        nuclei_segmentation_connectivity
        nuclei_segmentation_watershed_parallel
    """
    method = params['nuclei_segmentation_segmentation_method']
    if method == 'watershed':
        maxima_method = params['nuclei_segmentation_maxima_method']
        metric = params['nuclei_segmentation_metric']
        footprint = params['nuclei_segmentation_footprint']
        connectivity = params['nuclei_segmentation_connectivity']
        watershed_parallel = params['nuclei_segmentation_watershed_parallel']
        segments = watershed(smoothed_data, detection_mask, voxel_size, maxima_method, metric, watershed_parallel,
                             footprint, connectivity)

        return segments * detection_mask

    raise NucleiSegmentationError('Unknown watershed method: %s' % method)


def watershed(smoothed_data, detection_mask, voxel_size, maxima_method, metric, watershed_parallel, footprint,
              connectivity):
    """Run the watershed algorithm - surface calculation, marker finding, and segmentation."""
    metric = calculate_metric(smoothed_data, detection_mask, voxel_size, metric)
    labelled_maxima = find_and_label_maxima(metric, detection_mask, maxima_method, footprint)
    return segment(metric, labelled_maxima, connectivity, detection_mask, watershed_parallel)


def calculate_metric(smoothed_data, detection_mask, voxel_size, metric):
    """Determine the metric image that should be used for segmentation."""
    if metric == 'background_distance':
        return edt.edt(detection_mask, anisotropy=voxel_size)  # pylint: disable=c-extension-no-member
    elif metric == 'data':
        return smoothed_data

    raise NucleiSegmentationError('Unknown watershed metric: %s' % metric)


def find_and_label_maxima(metric, mask, method, footprint):
    """Find local maxima for determining markers (seeds) for segmentation algorithm."""
    logging.info('Watershed: find local maxima with method=%s', method)
    if method == 'region_max':
        maxima = mahotas.regmax(metric, Bc=np.ones(footprint))
        maxima = np.where(mask, maxima, 0)
    elif method == 'local_max':
        maxima = feature.peak_local_max(metric, indices=False, footprint=np.ones(footprint), labels=mask)

    logging.info('Watershed: label maxima')
    labels, _ = ndimage.label(maxima, structure=np.ones([3] * len(metric.shape)))
    return labels


def segment(metric, markers, connectivity, mask, parallel):
    """Segment the image based on an implementation of the watershed algorithm."""
    logging.info('Watershed: watershed')
    surface = metric.max() - metric

    if parallel:
        object_slices = ndimage.find_objects(mask)
        segments = np.zeros_like(markers)
        for oslice in object_slices:
            shed = morphology.watershed(surface[oslice],
                                        markers=markers[oslice],
                                        connectivity=connectivity,
                                        mask=mask[oslice])
            segments[oslice] = shed
    else:
        segments = morphology.watershed(surface, markers=markers, connectivity=connectivity, mask=mask)
    return segments.astype(np.uint32)  # Convert from int32 to uint32
