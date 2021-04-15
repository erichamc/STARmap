"""Tests for featurization.detection."""
import dask.dataframe as dd
import pytest
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_detect_features_combinatorial(data_combinatorial, depth):
    image, df_expected, _ = data_combinatorial
    image = image[[0]]
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    df_actual = dd.concat(ddf_array.flatten().tolist())
    assert_eq(df_actual, df_expected)


@pytest.mark.smoke
@pytest.mark.filterwarnings(
    "ignore:All local maxima were in the margins.:UserWarning:trackpy.find"
)
def test_detect_features_combinatorial_chunked(data_combinatorial_chunked):
    image, df_expected, _ = data_combinatorial_chunked
    image = image[[0]]
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=(9, 9, 9)
    )
    df_actual = dd.concat(ddf_array.flatten().tolist())
    assert_eq(df_actual, df_expected)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_detect_features_sequential(data_sequential, depth):
    image, df_expected, _ = data_sequential
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    df_actual = dd.concat(ddf_array.flatten().tolist()).compute()
    assert_eq(df_actual, df_expected)


@pytest.mark.smoke
@pytest.mark.filterwarnings(
    "ignore:Image is completely black.:UserWarning:trackpy.find",
    "ignore:All local maxima were in the margins.:UserWarning:trackpy.find",
)
def test_detect_features_sequential_chunked(data_sequential_chunked):
    image, df_expected, _ = data_sequential_chunked
    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=(9, 9, 9)
    )
    df_actual = dd.concat(ddf_array.flatten().tolist()).compute()
    assert_eq(df_actual, df_expected)
