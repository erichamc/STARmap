"""Module for performing watershed algorithm."""

import logging

import dask.array as da
from dask_image import ndfilters
import edt
import mahotas
import numpy as np
import pandas as pd
from scipy import ndimage, stats
from skimage import draw, exposure, feature, filters, morphology

CELL_BODY_BG_SAMPLES = 1000 * 1000


class CellSegmentationError(Exception):
    pass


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
    rescaled_d = da.from_array(rescaled, chunks=256)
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


def cellbody_segmentation(nuclei_labels, voxel_size_nm, param_dct):
    if param_dct['cell_body_segmentation_method'] != 'constant_dilation':
        raise CellSegmentationError('Cannot segment cell bodies with method %s' %
                                    param_dct['cell_body_segmentation_method'])

    dilation = param_dct['cell_body_segmentation_dilation_size_nm'] / voxel_size_nm
    logging.info('Dilation footprint size: %s/%s = %s', param_dct['cell_body_segmentation_dilation_size_nm'],
                 voxel_size_nm, dilation)
    footprint = draw.ellipsoid(*dilation)
    footprint = footprint[1:-1, 1:-1, 1:-1]  # Get rid of zero padding that skimage.draw includes
    return cell_body_via_constant_dilation(nuclei_labels, footprint)


def cell_body_via_constant_dilation(nuclei_labels, footprint):
    """Dilate a labelled segmentation image to determined the cell body.  Any overlapping regions are considered background."""
    logging.info('Detecting cell bodies with constant dilation footprint')

    nuclei_labels = da.from_array(nuclei_labels, chunks=512)

    # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
    labels_max = ndfilters.maximum_filter(nuclei_labels, footprint=footprint)

    # Create a corresponding image where the minimum label "wins" in contested regions.
    dtype_max = np.iinfo(nuclei_labels.dtype).max
    labels_min = da.where(nuclei_labels == 0, dtype_max, nuclei_labels)  # Change background to max value
    labels_min = ndfilters.minimum_filter(labels_min, footprint=footprint)

    # Find regions where max & min agree.  This are where the regions between labels are correct.
    # It is OK that there may be nuclear regions that overlapped with other cells which will be now considered background.
    labels_minmax = da.where(labels_max == labels_min, labels_max, 0)

    # Now, zero out the regions of the original labels (nuclei), leaving only the cell body.
    result = da.where(nuclei_labels != 0, 0, labels_minmax)

    return result.compute()


def cellbody_seg_ana_count_sig_pixels(data, labels, channel_skip):
    logging.info('Analyzing significant pixels')
    bincount = np.bincount(labels.ravel())
    bincount[0] = 0  # Do not do any work for background pixels.  pylint: disable=unsupported-assignment-operation
    labels_of_interest = np.nonzero(bincount > 0)  # Ignore small regions
    labels_of_interest = labels_of_interest[0]  # Convert 1-item tuple to single item.

    df_list = []
    for chn, chn_data in enumerate(data):
        if chn != channel_skip:
            logging.info('Working on channel %d', chn)

            samples = np.random.choice(chn_data.ravel(), size=CELL_BODY_BG_SAMPLES)
            _, critlower, critupper = stats.sigmaclip(samples)
            mean = (critlower + critupper) / 2.0

            counts = ndimage.measurements.sum(chn_data > critupper, labels, labels_of_interest)
            sums = ndimage.measurements.sum(chn_data - mean, labels, labels_of_interest)

            chn_df = pd.DataFrame(labels_of_interest, columns=['segment_label'])
            chn_df['channel'] = chn
            chn_df['cell_body_pixel_sum'] = sums
            chn_df['cell_body_pixel_count'] = counts
            df_list.append(chn_df)

    return pd.concat(df_list, ignore_index=True)


def cellbody_scale_labels(labels, series):
    logging.info('Scaling labels')

    # TODO: handle empty dataframe better
    if series.shape[0] == 0:
        return np.zeros([1] + list(labels.shape), dtype=np.int)

    desired_labels = series.index.unique(level='segment_label')
    num_channels = series.index.unique(level='channel').max() + 1

    def _scale_labels(chunk):
        shape = [num_channels] + list(chunk.shape)
        result = np.zeros(shape, dtype=np.float32)
        unique_labels = desired_labels.intersection(np.unique(chunk))

        for label in unique_labels:
            mask = chunk == label  # 3d mask
            for chn, value in series.loc[label].items():
                result[chn, mask] = value
        return result

    arr = da.from_array(labels, chunks=128)
    arr = arr.map_blocks(_scale_labels, new_axis=0, dtype=np.float32)
    return arr.compute()
