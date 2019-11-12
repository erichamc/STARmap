"""Tests for registration.py module."""
import numpy as np
import pandas as pd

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
        'centroid_z': [0., 1.5],
        'centroid_y': [0., 1.5],
        'centroid_x': [0., 2.0],
        'segment_label': [1, 2],
        'segment_num_pixels': [1, 4],
        'segment_signal_sum': [1., 4.],
    })
    pd.testing.assert_frame_equal(actual, expected)
