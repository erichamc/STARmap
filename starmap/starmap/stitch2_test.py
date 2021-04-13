"""Tests of stitching algorithm."""

import dask
import dask.array as da
import numpy as np
import skimage

from starmap import stitch2


def test_camera():
    """Test stitching on test data split into two overlapping images."""
    data_overlap = 64  # Real overlap in data between the two images.
    stitch_overlap = 64  # What overlap to use in the stitching algorithm
    stitch_channel = 0

    camera = skimage.data.camera()  # 512 x 512
    end_slice = slice(256 - data_overlap, 512 - data_overlap)
    data = {
        0: camera[:256, :256],
        1: camera[:256, end_slice],
        2: camera[end_slice, :256],
        3: camera[end_slice, end_slice],
    }

    # Reshape to single-channel arrays with z-size of 1.
    for idx, fov in data.items():
        data[idx] = da.from_array(fov).reshape((1, 1, 256, 256))

    layout = [
        [
            [0, 1],
            [2, 3],
        ]
    ]

    result = dask.delayed(stitch2.stitch_matrix)(
        data, layout, stitch_channel, stitch_overlap, upsample_factor=1
    )
    result = result.compute()

    # Assert identity with cropped region of original image.
    np.testing.assert_array_equal(
        result[0, 0], camera[: 512 - data_overlap, : 512 - data_overlap]
    )
