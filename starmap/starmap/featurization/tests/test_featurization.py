import dask
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
def test_sequential_xr(data_sequential):
    image, dfc_exp, dfs_exp = data_sequential
    rounds = pd.Series([3, 4], dtype=np.int8)
    channels = pd.Series([0, 2], dtype=np.int8)
    arr = xr.DataArray(
        image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": rounds, "channel": channels},
        attrs={"resolution": [100, 100, 100]},
    )
    dfc_exp["round_detected"] = dfc_exp["round_detected"].map(rounds)
    dfc_exp["channel_detected"] = dfc_exp["channel_detected"].map(channels)
    dfs_exp["round"] = dfs_exp["round"].map(rounds)
    dfs_exp["channel"] = dfs_exp["channel"].map(channels)

    ddf_coords, ddf_signal = featurization.featurize_xr(
        arr, diameter_nm=900, minmass=1000, separation_nm=900, crop_nm=300
    )

    assert_eq(ddf_coords, dfc_exp)
    assert_eq(ddf_signal, dfs_exp)


@pytest.mark.smoke
def test_combinatorial_xr(comb_testdata):
    """Test featurization with xarray inputs."""
    rounds = pd.Series([3, 4], dtype=np.int8)
    channels = pd.Series([0, 2], dtype=np.int8)
    arr = xr.DataArray(
        comb_testdata.image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": [3, 4], "channel": [0, 2]},
        attrs={"resolution": [100, 100, 100]},
    )
    comb_testdata.df_coords["round_detected"] = comb_testdata.df_coords[
        "round_detected"
    ].map(rounds)
    comb_testdata.df_coords["channel_detected"] = comb_testdata.df_coords[
        "channel_detected"
    ].map(channels)
    comb_testdata.df_signal["round"] = comb_testdata.df_signal["round"].map(rounds)
    comb_testdata.df_signal["channel"] = comb_testdata.df_signal["channel"].map(
        channels
    )

    result = featurization.featurize_combinatorial_xr(
        arr,
        diameter_nm=900,
        minmass=1000,
        separation_nm=900,
        crop_nm=300,
        barcode_to_gene=comb_testdata.barcode_to_gene,
        confidence_threshold=5,
    )
    ddf_coords, ddf_signal, ddf_gene, ddf_barcode = dask.compute(*result)

    assert_eq(ddf_coords, comb_testdata.df_coords)
    assert_eq(ddf_signal, comb_testdata.df_signal)
