import dask
import numpy as np
import pytest
import xarray as xr
from dask.array.utils import assert_eq as da_assert_eq
from dask.dataframe.utils import assert_eq as ddf_assert_eq

from starmap import featurization


@pytest.mark.smoke
def test_sequential(data_sequential):
    image, df_expected, signal_expected = data_sequential
    diameter = (9, 9, 9)
    minmass = 1000
    separation = (9, 9, 9)
    crop = (3, 3, 3)
    df, signal = featurization.featurize(image, diameter, minmass, separation, crop)
    assert df.npartitions == 1
    ddf_assert_eq(df, df_expected)
    da_assert_eq(signal.compute(), signal_expected)


@pytest.mark.smoke
def test_combinatorial(data_combinatorial):
    image, df_expected, signal_expected, barcode_to_gene = data_combinatorial
    diameter = (9, 9, 9)
    minmass = 1000
    separation = (9, 9, 9)
    crop = (3, 3, 3)
    result = featurization.featurize_combinatorial(
        image, diameter, minmass, separation, crop, barcode_to_gene
    )
    df, signal, barcodes, confidences = dask.compute(*result)

    ddf_assert_eq(df, df_expected)
    da_assert_eq(signal, signal_expected)
    barcodes_expected = [[0, 1], [0, 0], [1, 0], [1, 1]]
    da_assert_eq(barcodes, barcodes_expected)
    confidences_expected = np.full((4, 2), np.inf)
    da_assert_eq(confidences, confidences_expected)


@pytest.mark.smoke
def test_combinatorial_xr(data_combinatorial):
    """Test featurization with xarray inputs."""
    image, df_expected, signal_expected, barcode_to_gene = data_combinatorial
    arr = xr.DataArray(
        image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": [3, 4], "channel": [0, 2]},
        attrs={"resolution": [100, 100, 100]},
    )
    barcode_to_gene = xr.DataArray(barcode_to_gene, dims=["round0", "round1"])

    ddf, signal, barcode, confidence = featurization.featurize_combinatorial_xr(
        arr,
        diameter_nm=900,
        minmass=1000,
        separation_nm=900,
        crop_nm=300,
        barcode_to_gene=barcode_to_gene,
        confidence_threshold=5,
    )
    ddf, signal, barcode, confidence = dask.compute(ddf, signal, barcode, confidence)
    dataset = xr.Dataset(
        {"signal": signal, "barcode": barcode, "confidence": confidence},
        coords={"feature": ddf.index},
    )

    ddf_assert_eq(ddf, df_expected)

    coords = [("feature", [0, 1, 4294967296, 4294967297]), ("round", [3, 4])]
    dataset_expected = xr.Dataset(
        {
            "signal": xr.DataArray(
                signal_expected, coords=coords + [("channel", [0, 2])]
            ),
            "barcode": xr.DataArray([[0, 1], [0, 0], [1, 0], [1, 1]], coords=coords),
            "confidence": xr.DataArray(np.full((4, 2), np.inf), coords=coords),
        }
    )
    xr.testing.assert_allclose(dataset, dataset_expected)
