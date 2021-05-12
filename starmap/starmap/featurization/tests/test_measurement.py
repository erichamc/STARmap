"""Tests for featurization.measurement."""
import dask.dataframe as dd
import numpy as np
import pytest
from dask.dataframe.utils import assert_eq

from starmap.featurization import measurement


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_sequential(seq_testdata, depth):
    """Basic tests of measure signal of dots."""
    td = seq_testdata
    ddf_array = np.empty(seq_testdata.image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(td.df_coords, npartitions=2, sort=False)
    ddf_signal = measurement.measure_signal(
        td.image, ddf_array, crop=(3, 3, 3), depth=depth
    )
    assert_eq(ddf_signal, td.df_signal)


@pytest.mark.smoke
def test_sequential_chunked(seq_testdata_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    td = seq_testdata_chunked
    ddf_signal = measurement.measure_signal(
        td.image, td.df_coords, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(ddf_signal, td.df_signal)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (1, 1, 1)])
def test_combinatorial(comb_testdata, depth):
    """Basic tests of measure signal of dots."""
    td = comb_testdata
    ddf_array = np.empty(td.image.numblocks[2:], dtype=object)
    ddf_array[0, 0, 0] = dd.from_pandas(td.df_coords, npartitions=2, sort=False)
    ddf_signal = measurement.measure_signal(
        td.image, ddf_array, crop=(3, 3, 3), depth=depth
    )
    assert_eq(ddf_signal, td.df_signal)


@pytest.mark.smoke
def test_combinatorial_chunked(comb_testdata_chunked):
    """Basic tests of measure signal of dots with a chunked image."""
    td = comb_testdata_chunked
    ddf_signal = measurement.measure_signal(
        td.image, td.df_coords, crop=(3, 3, 3), depth=(1, 1, 1)
    )
    assert_eq(ddf_signal, td.df_signal)
