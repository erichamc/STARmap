"""Tests of stitching algorithm."""

import dask.array as da
import numpy as np
import skimage

from . import stitch


def test_brick():
    """Test stitching on test data split into two overlapping images."""
    data_overlap = 32  # Real overlap in data between the two images.
    stitch_overlap = 50  # What overlap to use in the stitching algorithm
    stitch_channel = 0

    # Two arrays are 256x256, with an overlapping region.  Reshape is done to make images 3-d.
    data = skimage.data.brick()
    arr0 = da.from_array(data[:256, :256].reshape((1, 1, 256, 256)))
    arr1 = da.from_array(data[:256, 256 - data_overlap:512 - data_overlap].reshape((1, 1, 256, 256)))

    # The images are fed in as arrays.
    array_matrix = np.empty((1, 1, 2), dtype=object)
    array_matrix[0, 0, 0] = arr0
    array_matrix[0, 0, 1] = arr1

    result = stitch.stitch_matrix(array_matrix, stitch_channel, stitch_overlap)

    assert result.shape == (1, 1, 256, 512 - data_overlap)
    # Assert identity with cropped region of original image.
    np.testing.assert_array_equal(data[:256, :512 - data_overlap], result[0, 0])
