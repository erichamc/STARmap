"""Tests for featurization.detection."""
import numpy as np
import pytest
from dask.dataframe.utils import assert_eq

from starmap.featurization import detection


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_sequential(seq_testdata, depth):
    td = seq_testdata
    ddf_array = detection.detect_features(
        td.image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        depth=depth,
    )
    assert ddf_array.shape == (1, 1, 1)
    assert ddf_array[0, 0, 0].npartitions == 1
    assert_eq(ddf_array[0, 0, 0], td.df_coords)


@pytest.mark.smoke
def test_sequential_chunked(seq_testdata_chunked):
    td = seq_testdata_chunked
    ddf_array = detection.detect_features(
        td.image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        depth=(9, 9, 9),
    )
    assert ddf_array.shape == td.df_coords.shape
    for idx in np.ndindex(*ddf_array.shape):
        assert ddf_array[idx].npartitions == 1
        assert_eq(ddf_array[idx], td.df_coords[idx], check_divisions=False)


@pytest.mark.smoke
@pytest.mark.parametrize("depth", [None, (9, 9, 9)])
def test_combinatorial(comb_testdata, depth):
    image = comb_testdata.image[[0]]
    ddf_array = detection.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    assert ddf_array.shape == (1, 1, 1)
    assert ddf_array[0, 0, 0].npartitions == 1
    assert_eq(ddf_array[0, 0, 0], comb_testdata.df_coords)


@pytest.mark.smoke
def test_combinatorial_chunked(comb_testdata_chunked):
    td = comb_testdata_chunked
    image = td.image[[0]]
    ddf_array = detection.detect_features(
        image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        depth=(9, 9, 9),
    )
    assert ddf_array.shape == td.df_coords.shape
    for idx in np.ndindex(*ddf_array.shape):
        assert ddf_array[idx].npartitions == 1
        assert_eq(ddf_array[idx], td.df_coords[idx], check_divisions=False)
