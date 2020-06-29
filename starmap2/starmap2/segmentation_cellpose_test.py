"""Tests for segmentation.py module."""
import os

import numpy as np
import pytest
import tifffile

from . import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.xfail
@pytest.mark.gpu
@pytest.mark.slow  # about 3 minutes
def test_segment_cellpose(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = tifffile.imread(os.path.join(TESTDATA, 'segment_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, 'segment_expected.tiff'))

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    gpu=True,
                                                    net_avg=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=None)

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert actual.max() == expected.max()  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001
