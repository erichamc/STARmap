import dask
import numpy as np
import pytest
import xarray as xr
from dask.array.utils import assert_eq as da_assert_eq
from dask.dataframe.utils import assert_eq as ddf_assert_eq

from starmap import featurization


@pytest.mark.smoke
def test_combinatorial(data_combinatorial):
    image, df_expected, signal_expected = data_combinatorial

    diameter = (9, 9, 9)
    minmass = 1000
    separation = (9, 9, 9)
    crop = (3, 3, 3)
    bc2g = [["gene00", "gene01"], ["gene10", "gene11"]]

    result = featurization.featurize(image, diameter, minmass, separation, crop, bc2g)
    df, signal, genes, barcodes, confidences = dask.compute(*result)

    ddf_assert_eq(df, df_expected)

    da_assert_eq(signal, signal_expected)

    genes_expected = ["gene01", "gene00", "gene10", "gene11"]
    da_assert_eq(genes, genes_expected)

    barcodes_expected = [[0, 1], [0, 0], [1, 0], [1, 1]]
    da_assert_eq(barcodes, barcodes_expected)

    confidences_expected = np.full((4, 2), np.inf)
    da_assert_eq(confidences, confidences_expected)


@pytest.mark.smoke
def test_combinatorial_xr(data_combinatorial):
    """Test featurization with xarray inputs."""
    image, df_expected, signal_expected = data_combinatorial

    arr = xr.DataArray(
        image,
        dims=["round", "channel", "z", "y", "x"],
        attrs={"resolution": [100, 100, 100]},
    )
    barcode_to_gene = xr.DataArray(
        [["gene00", "gene01"], ["gene10", "gene11"]], dims=["round0", "round1"]
    )

    result = featurization.featurize_xr(
        arr,
        diameter_nm=900,
        minmass=1000,
        separation_nm=900,
        crop_nm=300,
        barcode_to_gene=barcode_to_gene,
    )
    df, signal, genes, barcodes, confidences = dask.compute(*result)

    ddf_assert_eq(df, df_expected)

    da_assert_eq(signal, signal_expected)

    genes_expected = ["gene01", "gene00", "gene10", "gene11"]
    da_assert_eq(genes, genes_expected)

    barcodes_expected = [[0, 1], [0, 0], [1, 0], [1, 1]]
    da_assert_eq(barcodes, barcodes_expected)

    confidences_expected = np.full((4, 2), np.inf)
    da_assert_eq(confidences, confidences_expected)
