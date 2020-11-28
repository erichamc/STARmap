"""Tests for segmentation.py module."""
# pylint: disable=unused-argument
import os

import dask
import numpy as np
import pytest
import tifffile
import xarray as xr

from starmap import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


def read(fname):
    img = tifffile.imread(os.path.join(TESTDATA, fname))
    return xr.DataArray(img.squeeze(), dims=['z', 'y', 'x'])


@pytest.mark.xfail(reason='Not all randomness seems controllable')
@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose():
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected.tiff')

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(1, 1, 1))
    actual = actual.compute().data

    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x224_expected.tiff'), actual, compress=9)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.xfail(reason='Not all randomness seems controllable')
@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose_smooth():
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    image = read('segment_80x224x224_input.tiff')
    expected = read('segment_80x224x224_expected_smooth.tiff')

    # Set net_avg and tile to False just for testing -- considerable speed-up, but worse accuracy
    actual = segmentation_cellpose.segment_cellpose(image,
                                                    'cyto',
                                                    diameter=30,
                                                    gpu=True,
                                                    net_avg=False,
                                                    augment=False,
                                                    tile=False,
                                                    cellprob_threshold=0,
                                                    depth=(1, 1, 1),
                                                    filter_sigma=(1, 1, 1))
    actual = actual.compute().data

    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x224_expected_smooth.tiff'), actual, compress=9)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.xfail(reason='Not all randomness seems controllable')
@pytest.mark.gpu
@pytest.mark.slow(reason='180 seconds')
def test_segment_cellpose_2blocks():
    """Verify some basic parameterizations of the segmentation algorithm work on a parallel chunks example."""
    image = read('segment_80x224x448_input.tiff')
    expected = read('segment_80x224x448_expected.tiff')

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

    with dask.config.set(scheduler='synchronous'):  # Do computations in series because they run on a GPU.
        actual = actual.compute().data

    # tifffile.imwrite(os.path.join(TESTDATA, 'segment_80x224x448_expected.tiff'), actual, compress=9)
    np.testing.assert_array_equal(actual, expected)
