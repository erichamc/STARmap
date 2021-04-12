"""Tests for measurement.py."""

import dask.array as da
from dask.array.utils import assert_eq
import dask.dataframe as dd
import numpy as np
import pandas as pd
from trackpy.artificial import draw_spots

import pytest

from starmap import featurization


@pytest.fixture(name='positions')
def positions_fixture():
    """Fixture of dot locations."""
    return np.array([[5, 14, 28], [8, 24, 11], [8, 26, 29], [44, 41, 29]])


@pytest.fixture(name='image')
def image_fixture(positions):
    """Fixture to create rounds of a dataset containing barcoded dots."""
    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[np.array([0, 1])], size=2)
    img01 = draw_spots(shape, positions[np.array([2, 3])], size=3)
    img10 = draw_spots(shape, positions[np.array([0, 2])], size=4)
    img11 = draw_spots(shape, positions[np.array([1, 3])], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    return da.asarray(image)



@pytest.mark.parametrize('chunks', [None, (2, 2, 25, 25, 25)])
def test_measure_signal(positions, image, chunks):
    """Basic tests of measure signal of dots."""
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    frame = pd.DataFrame(positions, columns=['z', 'y', 'x'])
    ddf_array[0, 0, 0] = dd.from_pandas(frame, npartitions=1)

    if chunks is not None:
        image = da.asarray(image, chunks=chunks)
    signal = featurization.measure_signal(image, ddf_array, crop=(1, 2, 1))

    expected = [[[257, 257, 0, 0], [0, 0, 369, 369]], [[424, 0, 424, 0], [0, 452, 0, 452]]]
    expected = np.array(expected, dtype=np.float32)
    assert_eq(signal, expected)
