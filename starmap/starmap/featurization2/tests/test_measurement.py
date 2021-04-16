"""Tests for featurization.measurement."""
import dask.dataframe as dd
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap.featurization2 import measurement


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_sequential(data_sequential, depth):
    """Basic tests of measure signal of dots."""
    image, df, signal_expected = data_sequential
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(df, npartitions=2, sort=False)
    signal = measurement.measure_signal(image, ddf_array, crop=(3, 3, 3), depth=depth)
    assert signal.numblocks[0] == 1
    assert signal.dtype == np.float32
    assert_eq(signal, signal_expected)


@pytest.mark.smoke
def test_sequential_chunked(data_sequential_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, signal_expected = data_sequential_chunked
    signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )

    df = dd.concat(ddf_array.flatten().tolist()).compute()
    permute = np.argsort(df.index)  # Expected signal given in dataframe index order.

    assert signal.numblocks[0] == ddf_array.size
    assert signal.dtype == np.float32
    assert_eq(signal.compute()[permute], signal_expected)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_combinatorial(data_combinatorial, depth):
    """Basic tests of measure signal of dots."""
    image, df, signal_expected = data_combinatorial[:3]
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(df, npartitions=2, sort=False)
    signal = measurement.measure_signal(image, ddf_array, crop=(3, 3, 3), depth=depth)
    assert signal.numblocks[0] == 1
    assert signal.dtype == np.float32
    assert_eq(signal, signal_expected)


@pytest.mark.smoke
def test_combinatorial_chunked(data_combinatorial_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, signal_expected = data_combinatorial_chunked[:3]
    signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )

    df = dd.concat(ddf_array.flatten().tolist()).compute()
    swap = np.argsort(df.index)  # Expected signal given in dataframe index order.

    assert signal.numblocks[0] == ddf_array.size
    assert signal.dtype == np.float32
    assert_eq(signal.compute()[swap], signal_expected)
