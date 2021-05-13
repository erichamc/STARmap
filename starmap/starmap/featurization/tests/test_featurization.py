import dask
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
def test_sequential_xr(seq_testdata):
    rounds = pd.Series([3, 4], dtype=np.int8)
    channels = pd.Series([0, 2], dtype=np.int8)
    arr = xr.DataArray(
        seq_testdata.image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": rounds, "channel": channels},
        attrs={"resolution": [100, 100, 100]},
    )
    ddf_coords, ddf_signal = featurization.featurize_xr(
        arr, diameter_nm=900, minmass=1000, separation_nm=900, crop_nm=300
    )
    df_coords_exp = seq_testdata.df_coords
    df_signal_exp = seq_testdata.df_signal
    featurization.remap_column(df_coords_exp, "round_detected", rounds)
    featurization.remap_column(df_coords_exp, "channel_detected", channels)
    featurization.remap_column(df_signal_exp, "round", rounds)
    featurization.remap_column(df_signal_exp, "channel", channels)

    assert_eq(ddf_coords, df_coords_exp)
    assert_eq(ddf_signal, df_signal_exp)


@pytest.mark.smoke
def test_combinatorial_xr(comb_testdata):
    """Test featurization with xarray inputs."""
    td = comb_testdata
    rounds = pd.Series([3, 4], dtype=np.int8)
    channels = pd.Series([0, 2], dtype=np.int8)
    arr = xr.DataArray(
        comb_testdata.image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": rounds, "channel": channels},
        attrs={"resolution": [100, 100, 100]},
    )
    featurization.remap_column(td.df_coords, "round_detected", rounds)
    featurization.remap_column(td.df_coords, "channel_detected", channels)
    featurization.remap_column(td.df_signal, "round", rounds)
    featurization.remap_column(td.df_signal, "channel", channels)
    featurization.remap_column(td.df_barcode, "round", rounds)
    featurization.remap_column(td.df_barcode, "call", channels)

    barcode_to_gene = {
        tuple(map(lambda x: channels[x], key)): value
        for key, value in td.barcode_to_gene.items()
    }

    result = featurization.featurize_combinatorial_xr(
        arr,
        diameter_nm=900,
        minmass=1000,
        separation_nm=900,
        crop_nm=300,
        barcode_to_gene=barcode_to_gene,
        confidence_threshold=5,
    )
    df_coords, df_signal, df_gene, df_barcode = dask.compute(*result)

    assert_eq(df_coords, comb_testdata.df_coords)
    assert_eq(df_signal, comb_testdata.df_signal)
    assert_eq(df_gene, comb_testdata.df_gene)
    assert_eq(df_barcode, comb_testdata.df_barcode)
