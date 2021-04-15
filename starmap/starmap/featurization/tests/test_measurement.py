"""Tests for featurization.measurement."""
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_sequential(data_sequential, depth):
    """Basic tests of measure signal of dots."""
    image, df, signal_expected = data_sequential
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = df
    signal = featurization.measure_signal(image, ddf_array, crop=(3, 3, 3), depth=depth)
    assert_eq(signal, signal_expected)


@pytest.mark.smoke
def test_sequential_chunked(data_sequential_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, signal_expected = data_sequential_chunked
    signal = featurization.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(signal, signal_expected)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_combinatorial(data_combinatorial, depth):
    """Basic tests of measure signal of dots."""
    image, df, signal_expected = data_combinatorial
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = df
    signal = featurization.measure_signal(image, ddf_array, crop=(3, 3, 3), depth=depth)
    assert_eq(signal, signal_expected)


@pytest.mark.smoke
def test_combinatorial_chunked(data_combinatorial_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, signal_expected = data_combinatorial_chunked
    signal = featurization.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(signal, signal_expected)
