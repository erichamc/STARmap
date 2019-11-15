"""Tests for registration.py module."""
import numpy as np
import pandas as pd
from scipy import ndimage

from . import cell_segmentation


def test_run_simple():
    """Simple test to verify basic functionality."""
    image = np.zeros((5, 5, 5))
    image[2, 2, 2] = 1

    vsize = np.array((1, 1, 1))
    params = {
        'watershed_filter_size_nm': 1,
        'watershed_smoothing_size_nm': 1,
        'watershed_fill_radius_nm': 1,
        'watershed_local_max_footprint_nm': 1,
        'watershed_connectivity_nm': 1,
    }

    actual = cell_segmentation.run(image, vsize, params)

    expected = np.zeros((5, 5, 5), dtype=np.int)
    expected[1:4, 1:4, 1:4] = 1

    np.testing.assert_array_equal(actual['areas'], expected)


def test_run_two_regions():
    """Verify two regions are found."""
    image = np.zeros((7, 7, 7))
    image[1, 1, 1] = 1
    image[5, 5, 5] = 1

    vsize = np.array((1, 1, 1))
    params = {
        'watershed_filter_size_nm': 1,
        'watershed_smoothing_size_nm': 1,
        'watershed_fill_radius_nm': 1,
        'watershed_local_max_footprint_nm': 1,
        'watershed_connectivity_nm': 1,
    }

    actual = cell_segmentation.run(image, vsize, params)

    expected = np.zeros((7, 7, 7), dtype=np.int)
    expected[0:3, 0:3, 0:3] = 1
    expected[2, 2, 2] = 0
    expected[4:7, 4:7, 4:7] = 2
    expected[4, 4, 4] = 0

    np.testing.assert_array_equal(actual['areas'], expected)


def test_stats_simple():
    """Verify stats calculation on a very simple image & segmentation."""
    data = np.ones((3, 3, 3))
    segmentation = np.zeros((3, 3, 3), dtype=np.int)
    segmentation[0, 0, 0] = 1
    segmentation[1:3, 1:3, 2] = 2
    actual = cell_segmentation.calculate_stats(data, segmentation, min_pixel_count=1)

    expected = pd.DataFrame({
        'centroid_z_px': [0., 1.5],
        'centroid_y_px': [0., 1.5],
        'centroid_x_px': [0., 2.0],
        'segment_label': [1, 2],
        'segment_num_pixels': [1, 4],
        'segment_signal_sum': [1., 4.],
    })
    pd.testing.assert_frame_equal(actual, expected)


def test_cell_body_via_constant_dilation_no_dilation():
    """Verify dilation works does nothing in 1-pixel dilation."""
    data = np.zeros((5, 5, 5), dtype=np.int)
    actual = cell_segmentation.cell_body_via_constant_dilation(data, np.array([[[1]]]))
    np.testing.assert_array_equal(actual, data)


def test_cell_body_via_constant_dilation_no_overlap():
    """Verify dilation works with labels which *do not* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[1, 1] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_segmentation.cell_body_via_constant_dilation(data, footprint)
    expected = np.array([[0, 1, 0, 0, 0], [1, 0, 1, 0, 0], [0, 1, 0, 2, 0], [0, 0, 2, 0, 2], [0, 0, 0, 2, 0]])
    np.testing.assert_array_equal(actual, expected)


def test_cell_body_via_constant_dilation_overlap():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[3, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_segmentation.cell_body_via_constant_dilation(data, footprint)
    expected = np.array([[0, 0, 0, 0, 0], [0, 0, 1, 0, 0], [0, 1, 0, 0, 0], [0, 0, 0, 0, 2], [0, 0, 0, 2, 0]])
    np.testing.assert_array_equal(actual, expected)


def test_cell_body_via_constant_dilation_overlap_neighbors():
    """Verify dilation works with labels which *do* overlap on dilation."""
    data = np.zeros((5, 5), dtype=np.int)
    data[2, 2] = 1
    data[2, 3] = 2

    footprint = ndimage.generate_binary_structure(2, 1)
    actual = cell_segmentation.cell_body_via_constant_dilation(data, footprint)
    expected = np.array([[0, 0, 0, 0, 0], [0, 0, 1, 2, 0], [0, 1, 0, 0, 2], [0, 0, 1, 2, 0], [0, 0, 0, 0, 0]])
    np.testing.assert_array_equal(actual, expected)


def test_cell_body_seg_ana_count_sig_pixels():
    params = {'cellbody_seg_ana_method': 'count_sig_pixels'}

    labels = np.zeros(100, dtype=np.int)
    labels[10:15] = 1
    labels[50:52] = 2

    data = np.full((3, 100), 100.0)
    data[1, 12:15] += 20  # Label overlap of 3 pixels
    data[1, 49:54] += 40  # Label overlap of 2 pixels
    data[2, 9:11] += 20  # Label overlap of 1 pixels
    data[2, 50:52] += 40  # Label overlap of 2 pixels

    actual = cell_segmentation.cellbody_seg_ana(data, labels, 0, params)

    expected = pd.DataFrame({
        'segment_label': [1, 2, 1, 2],
        'channel': [1, 1, 2, 2],
        'cellbody_pixel_count': [3., 2., 1., 2.],
        'cellbody_pixel_sum': [60., 80., 20., 80.],
    })
    expected = expected.set_index(['segment_label', 'channel'])

    # Setting check_like means the order of index/columns is irrelevant.
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_cellbody_scale_labels():
    labels = np.zeros(10, dtype=np.int)
    labels[1:4] = 1
    labels[8:9] = 2
    stats_df = pd.DataFrame({
        'segment_label': [1, 2, 1, 2],
        'channel': [1, 1, 2, 2],
        'cellbody_pixel_count': [3., 2., 1., 2.],
    })
    stats = stats_df.set_index(['segment_label', 'channel'])['cellbody_pixel_count']
    actual = cell_segmentation.cellbody_scale_labels(labels, stats)

    expected = np.zeros((3, 10))

    expected[1][labels == 1] = 3
    expected[1][labels == 2] = 2
    expected[2][labels == 1] = 1
    expected[2][labels == 2] = 2

    np.testing.assert_equal(actual, expected)
