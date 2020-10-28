"""Tests for segmentation.py module."""
# pylint: disable=unused-argument
import os

import dask
import mxnet
import numpy as np
import pytest
import tifffile
import xarray as xr

from starmap import segmentation_cellpose

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(name='mxrandom')
def mxrandom_fixture():
    """Sets a deterministic seed for the random number generator."""
    mxnet.random.seed(42)


def read(prefix):
    img = tifffile.imread(os.path.join(TESTDATA, f'{prefix}_input.tiff'))
    expected = tifffile.imread(os.path.join(TESTDATA, f'{prefix}_expected.tiff'))
    return wrap_xr(img.squeeze()), wrap_xr(expected.squeeze())


def wrap_xr(img):
    return xr.DataArray(img, dims=['z', 'y', 'x'])


@pytest.mark.gpu
@pytest.mark.slow(reason='35 seconds')
def test_segment_cellpose(random, mxrandom):
    """Verify some basic parameterizations of the segmentation algorithm work on a simple example."""
    prefix = 'segment_80x224x224'
    image, expected = read(prefix)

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

    # tifffile.imwrite(os.path.join(TESTDATA, f'{prefix}_expected.tiff'), actual, compress=9)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.xfail(reason='Not all randomness seems controllable')
@pytest.mark.gpu
@pytest.mark.slow(reason='180 seconds')
def test_segment_cellpose_2blocks(random, mxrandom):
    """Verify some basic parameterizations of the segmentation algorithm work on a parallel chunks example."""
    prefix = 'segment_80x224x448'
    image, expected = read(prefix)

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

    # tifffile.imwrite(os.path.join(TESTDATA, f'{prefix}_expected.tiff'), actual, compress=9)
    np.testing.assert_array_equal(actual, expected)
