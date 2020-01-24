"""Tests of stitching algorithm."""

import dask.array as da
import numpy as np
import skimage

from . import stitch


def test_camera():
    """Test stitching on test data split into two overlapping images."""
    data_overlap = 32  # Real overlap in data between the two images.
    stitch_overlap = 50  # What overlap to use in the stitching algorithm
    stitch_channel = 0

    # Two arrays are 256x256, with an overlapping region.  Reshape is done to make images 3-d.
    data = skimage.data.camera()
    arr0 = da.from_array(data[:256, :256])
    arr1 = da.from_array(data[:256, 256 - data_overlap:512 - data_overlap])

    arr = {
        0: arr0.reshape(1, 1, 256, 256),
        1: arr1.reshape(1, 1, 256, 256),
    }

    # The images are fed in as arrays.
    layout = np.empty((1, 1, 2), dtype=object)
    layout[0, 0, 0] = 0
    layout[0, 0, 1] = 1

    result = stitch.stitch_matrix(arr, layout, stitch_channel, stitch_overlap, min_match=2)

    assert result.shape == (1, 1, 256, 512 - data_overlap)
    # Assert identity with cropped region of original image.
    np.testing.assert_array_equal(data[:256, :512 - data_overlap], result[0, 0])
