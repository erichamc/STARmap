"""Module for performing watershed algorithm."""

import logging

import dask.array as da
from dask_image import ndfilters
import edt
import mahotas
import numpy as np
import pandas as pd
from scipy import ndimage
from skimage import exposure, feature, filters, morphology


def run(data, voxel_size_zyx_nm, watershed_params):
    """Run a basic watershed to segment an image."""

    to_int = lambda v: np.ceil(v).astype(np.int)

    p = watershed_params  # pylint: disable=invalid-name
    if p['watershed_filter_size_nm']:
        filter_size = to_int(p['watershed_filter_size_nm'] / voxel_size_zyx_nm)
    else:
        filter_size = None
    if p['watershed_smoothing_size_nm']:
        smoothing_size = to_int(p['watershed_smoothing_size_nm'] / voxel_size_zyx_nm)
    else:
        smoothing_size = None
    fill_radius = to_int(p['watershed_fill_radius_nm'] / voxel_size_zyx_nm[2])
    local_max_fp = to_int(p['watershed_local_max_footprint_nm'] / voxel_size_zyx_nm)
    connectivity = to_int(p['watershed_connectivity_nm'] / voxel_size_zyx_nm[2])

    logging.info(
        """Running watershed:
    data.shape = %s
    filter_size = %s
    smoothing_size = %s
    fill_radius = %s
    local_max = %s
    connectivity = %s
    """, data.shape, filter_size, smoothing_size, fill_radius, local_max_fp, connectivity)

    rescaled = exposure.rescale_intensity(data.astype(np.float))

    # Filtering is much faster using dask
    rescaled_d = da.from_array(rescaled, chunks=(66, 256, 256))
    logging.info('Filtering')
    if isinstance(filter_size, np.ndarray) or filter_size:
        filtered_d = ndfilters.median_filter(rescaled_d, size=filter_size)
    else:
        filtered_d = rescaled_d
    logging.info('Smoothing')
    if isinstance(smoothing_size, np.ndarray) or smoothing_size:
        smoothed_d = ndfilters.gaussian_filter(filtered_d, sigma=smoothing_size)
    else:
        smoothed_d = filtered_d
    smoothed = smoothed_d.compute()

    logging.info('Thresholding')
    threshold = filters.threshold_otsu(smoothed)
    thresholded = smoothed >= threshold

    # Fill holes
    logging.info('Fill holes')
    if fill_radius:
        fill_size = (4.0 / 3.0) * np.pi * (fill_radius**3)
        filled = morphology.remove_small_holes(thresholded, fill_size)
    else:
        filled = thresholded

    # Watershed
    logging.info('Watershed: distances')
    distances = mahotas.stretch(edt.edt(filled, anisotropy=voxel_size_zyx_nm))  # pylint: disable=c-extension-no-member

    logging.info('Watershed: max')
    maxima = feature.peak_local_max(distances, indices=False, footprint=np.ones(local_max_fp))

    logging.info('Watershed: label')
    spots, _ = ndimage.label(maxima, structure=np.ones((3, 3, 3)))

    logging.info('Watershed: watershed')
    surface = (distances.max() - distances)
    areas = morphology.watershed(surface, spots, connectivity=connectivity)  # Same dtype as spots

    areas *= filled

    return {
        'rescaled': rescaled,
        'smoothed': smoothed,
        'thresholded': thresholded,
        'filled': filled,
        'areas': areas,
    }


def randomize_labels(image):
    """For visualizing colormaps, relabel such that neighboring regions will not have similar labels."""
    labels = np.unique(image)  # This is sorted
    assert labels[0] == 0, 'Background pixels not present in labeling'

    labels_new = np.zeros_like(labels)
    labels_new[1:] = np.random.permutation(labels[1:])  # Do not relabel background.

    label_mapping = dict(zip(labels, labels_new))
    vfunc = np.vectorize(lambda label: label_mapping[label])
    return vfunc(image)


def calculate_stats(image, segmentation, min_pixel_count):
    """Return statistics about each segmentation region.

    Args:
      image: ndarray of signal
      segmentation: ndarray representing regions by positive integers

    Returns:
       Pandas dataframe with one row of statistics per segmentation region.
    """

    bincount = np.bincount(segmentation.ravel())
    bincount[0] = 0  # Do not do any work for background pixels.  pylint: disable=unsupported-assignment-operation
    labels_of_interest = np.nonzero(bincount >= min_pixel_count)  # Ignore small regions
    labels_of_interest = labels_of_interest[0]  # Convert 1-item tuple to single item.

    centroids = ndimage.measurements.center_of_mass(image, segmentation, labels_of_interest)
    sums = ndimage.measurements.sum(image, segmentation, labels_of_interest)

    segmentation_stats = pd.DataFrame(centroids, columns=['centroid_z_px', 'centroid_y_px', 'centroid_x_px'])
    segmentation_stats['segment_label'] = labels_of_interest
    segmentation_stats['segment_num_pixels'] = bincount[labels_of_interest]
    segmentation_stats['segment_signal_sum'] = sums

    return segmentation_stats


def dilate_numpy(labels, footprint):
    """Dilate a labelled segmentation image.  Any overlapping regions are considered background.

    Numpy version, in case the dask version does not work out.
    """

    # Use maximum filter on labels to create a dilated image in which the maximum label "wins".
    labels_max = ndimage.maximum_filter(labels, footprint=footprint)

    # Create a corresponding image where the minimum label "wins" in contested regions.
    dtype_max = np.iinfo(labels.dtype).max
    labels_min = np.where(labels == 0, dtype_max, labels)  # Change background to max value
    labels_min = ndimage.minimum_filter(labels_min, footprint=footprint)

    # Find regions where max & min agree.  This is where the regions between labels are now correct.
    labels_minmax = np.where(labels_max == labels_min, labels_max, 0)

    # It is possible that a neighboring region dilated and overwrote an original region.  So we overwrite
    # the original regions back into final image.
    return np.where(labels != 0, labels, labels_minmax)


def dilate(labels, footprint):
    """Dilate a labelled segmentation image.  Any overlapping regions are considered background."""
    labels = da.from_array(labels, chunks=512)

    # Use maximum filter on labels to create a dilated image in which the maximum label "wins".
    labels_max = ndfilters.maximum_filter(labels, footprint=footprint)

    # Create a corresponding image where the minimum label "wins" in contested regions.
    dtype_max = np.iinfo(labels.dtype).max
    labels_min = da.where(labels == 0, dtype_max, labels)  # Change background to max value
    labels_min = ndfilters.minimum_filter(labels_min, footprint=footprint)

    # Find regions where max & min agree.  This is where the regions between labels are now correct.
    labels_minmax = da.where(labels_max == labels_min, labels_max, 0)

    # It is possible that a neighboring region dilated and overwrote an original region.  So we overwrite
    # the original regions back into final image.
    result = da.where(labels != 0, labels, labels_minmax)

    return result.compute()
