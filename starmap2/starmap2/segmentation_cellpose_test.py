"""Tests for segmentation.py module."""
import os
from pathlib import Path

import dask.array as da
import numpy as np
import pytest
import tifffile

from . import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.mark.slow
def test_segment_cellpose(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = tifffile.imread(os.path.join(TESTDATA, 'segment_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, 'segment_expected.tiff'))
    model_dir = os.path.join(TESTDATA, 'cellpose_models')

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    gpu=False,
                                                    net_avg=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=0,
                                                    model_dir=Path(model_dir))

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert actual.max() == expected.max()  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001


@pytest.mark.xfail  # Something is random in the algo that does not respect the random seed setting
@pytest.mark.gpu
@pytest.mark.slow  # Slow with GPU (~minute).  Super-duper slow without GPU (hours of CPU time?).
def test_segment_cellpose_chunked(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = tifffile.imread(os.path.join(TESTDATA, 'segment_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, 'segment_expected_chunk.tiff'))
    model_dir = os.path.join(TESTDATA, 'cellpose_models')

    image = da.from_array(image, chunks=(80, 128, 128))
    depth = (0, 96, 96)

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    gpu=True,
                                                    net_avg=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=depth,
                                                    model_dir=Path(model_dir))
    actual = actual.compute(scheduler='processes')

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert len(np.unique(actual)) == len(np.unique(expected))  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001
