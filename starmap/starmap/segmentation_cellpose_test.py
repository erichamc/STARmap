"""Tests for segmentation.py module."""
import os

import numpy as np
import pytest
import tifffile
import xarray as xr

from . import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


def read(prefix):
    img = tifffile.imread(os.path.join(TESTDATA, f'{prefix}_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, f'{prefix}_expected.tiff'))
    return wrap_xr(img.squeeze()), wrap_xr(expected.squeeze())


def wrap_xr(img):
    return xr.DataArray(img, dims=['z', 'y', 'x'])


@pytest.mark.gpu
@pytest.mark.slow  # 35 seconds
def test_segment_cellpose(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image, expected = read('segment_80x224x224')

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(0, 0, 0))

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed.
    assert actual.shape == expected.shape  # same shape
    assert len(np.unique(actual)) == len(np.unique(expected))  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001


@pytest.mark.xfail(reason='Seems to be something random in cellpose that causes this to fail on occassion.')
@pytest.mark.gpu
@pytest.mark.slow  # about 3 minutes
def test_segment_cellpose_2blocks(random):  # pylint: disable=unused-argument
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image, expected = read('segment_80x224x448')

    image = image.chunk({'x': 224})

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(0, 200, 200))

    actual = actual.compute(schedule='synchronous')  # Do block computations in parallel.

    # Check some basic info.  Something random is happening that does not respect setting
    # of the random seed, so detailed comparison fails.
    assert actual.shape == expected.shape  # same shape
    assert len(np.unique(actual)) == len(np.unique(expected))  # same number of regions
    actual_nonzero = np.count_nonzero(actual)
    expected_nonzero = np.count_nonzero(expected)
    assert np.abs((actual_nonzero - expected_nonzero) / (actual_nonzero + expected_nonzero)) < 0.001
