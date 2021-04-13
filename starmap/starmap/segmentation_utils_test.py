"""Tests for segmentation_utils.py."""
import dask.array as da
import numpy as np
import pytest

from starmap import segmentation_utils


@pytest.mark.smoke
def test_remove_oob_and_offset():
    """Verify objects near borders are removed, but not in center region."""
    data = np.zeros((5, 5), dtype=np.int64)
    data[2, 2] = 1
    data[4, 4] = 2
    data[0:2, 0:2] = 3

    segmentation_utils.remove_oob_and_offset(data, depth=2)

    expected = np.zeros((5, 5), dtype=np.int64)
    expected[2, 2] = 1

    np.testing.assert_array_equal(data, expected)


@pytest.mark.smoke
def test_merge_segments():
    # Original image would have 2 chunks of size 4x4.  This data is the result of adding
    # a boundary of size depth around each each.
    depth = 2
    data = np.array(
        [
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0, 0],
            # Segment found in overlap regions of 2 neighboring chunks
            [0, 0, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 0, 2, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ]
    )
    data = da.from_array(data, chunks=8)

    # The "1" segment is transferred to the bottom chunk, and then everything is trimmed to
    # original size.
    expected = np.array(
        [
            [0, 0, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 1, 0],
            [0, 0, 1, 0],
            [0, 0, 1, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
        ]
    )

    actual = segmentation_utils.merge_segments(data, depth=depth, boundary="reflect")
    np.testing.assert_equal(actual, expected)


@pytest.mark.smoke
def test_merge_segments_across_corners():
    # Original image would have 4 chunks of size 2x2.  This data is the result of adding
    # a boundary of size depth around each each.
    depth = 1
    data = np.array(
        [
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 1, 1, 1, 1],
            [0, 0, 0, 0, 1, 1, 1, 1],
            [0, 0, 0, 0, 1, 1, 1, 1],
            [0, 0, 0, 0, 1, 1, 1, 1],
        ]
    )
    data = da.from_array(data, chunks=4)

    expected = np.array(
        [
            [0, 0, 0, 0],
            [0, 1, 1, 1],
            [0, 1, 1, 1],
            [0, 1, 1, 1],
        ]
    )

    actual = segmentation_utils.merge_segments(data, depth=depth, boundary="reflect")
    np.testing.assert_equal(actual, expected)
