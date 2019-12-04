"""Module for performing watershed algorithm."""

import logging

import dask.array as da
import dask.diagnostics as dd

import numpy as np
import pandas as pd
from scipy import ndimage, stats

CELL_BODY_BG_SAMPLES = 1000 * 1000


class CellSegmentationError(Exception):
    pass


def randomize_labels(image):
    """For visualizing colormaps, relabel such that neighboring regions will not have similar labels."""
    logging.info('Randomizing labels')
    labels = np.unique(image)  # This is sorted
    assert labels[0] == 0, 'Background pixels not present in labeling'

    labels_new = np.zeros_like(labels)
    labels_new[1:] = np.random.permutation(labels[1:])  # Do not relabel background.
    label_mapping = dict(zip(labels, labels_new))

    logging.info('  Relabeling')
    vfunc = np.vectorize(label_mapping.__getitem__)

    def relabel_chunk(chunk):
        return vfunc(chunk)

    image_arr = da.from_array(image, chunks=(image.shape[0], 256, 256))
    return image_arr.map_blocks(relabel_chunk).compute()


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
