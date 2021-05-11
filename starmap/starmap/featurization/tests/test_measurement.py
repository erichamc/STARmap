"""Tests for featurization.measurement."""
import dask.dataframe as dd
import numpy as np
import pytest
from dask.dataframe.utils import assert_eq

from starmap.featurization import measurement


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_sequential(data_sequential, depth):
    """Basic tests of measure signal of dots."""
    image, df_coords, df_signal_expected = data_sequential
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(df_coords, npartitions=2, sort=False)
    ddf_signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=depth
    )
    assert_eq(ddf_signal, df_signal_expected)


@pytest.mark.smoke
def test_sequential_chunked(data_sequential_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, df_signal_expected = data_sequential_chunked
    ddf_signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(ddf_signal, df_signal_expected)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_combinatorial(data_combinatorial, depth):
    """Basic tests of measure signal of dots."""
    image, df_coords, df_signal_expected = data_combinatorial[:3]
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(df_coords, npartitions=2, sort=False)
    ddf_signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=depth
    )
    assert_eq(ddf_signal, df_signal_expected)


@pytest.mark.smoke
def test_combinatorial_chunked(data_combinatorial_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    image, ddf_array, df_signal_expected = data_combinatorial_chunked[:3]
    ddf_signal = measurement.measure_signal(
        image, ddf_array, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(ddf_signal, df_signal_expected)
