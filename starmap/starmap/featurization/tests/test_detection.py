"""Tests for featurization.detection."""
import numpy as np
import pytest
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_sequential(data_sequential, depth):
    image, df_expected = data_sequential[:2]
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    assert ddf_array.shape == (1, 1, 1)
    assert ddf_array[0, 0, 0].npartitions == 1
    assert_eq(ddf_array[0, 0, 0], df_expected)


@pytest.mark.smoke
def test_sequential_chunked(data_sequential_chunked):
    image, ddf_array_expected, _ = data_sequential_chunked
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=(9, 9, 9)
    )
    assert ddf_array.shape == ddf_array_expected.shape
    for idx in np.ndindex(*ddf_array.shape):
        assert ddf_array[idx].npartitions == 1
        assert_eq(ddf_array[idx], ddf_array_expected[idx], check_divisions=False)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_combinatorial(data_combinatorial, depth):
    image, df_expected = data_combinatorial[:2]
    df_expected = df_expected.drop(["gene", "num_bad_calls"], axis="columns")
    ddf_array = featurization.detect_features(
        image[[0]], diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    assert ddf_array.shape == (1, 1, 1)
    assert ddf_array[0, 0, 0].npartitions == 1
    assert_eq(ddf_array[0, 0, 0], df_expected)


@pytest.mark.smoke
def test_combinatorial_chunked(data_combinatorial_chunked):
    image, ddf_array_expected = data_combinatorial_chunked[:2]
    ddf_array = featurization.detect_features(
        image[[0]],
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        depth=(9, 9, 9),
    )
    assert ddf_array.shape == ddf_array_expected.shape
    for idx in np.ndindex(*ddf_array.shape):
        assert ddf_array[idx].npartitions == 1
        df_exp = ddf_array_expected[idx].drop(["gene", "num_bad_calls"], axis="columns")
        assert_eq(ddf_array[idx], df_exp, check_divisions=False)
