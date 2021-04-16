import dask
import numpy as np
import pytest
import xarray as xr
from dask.array.utils import assert_eq as da_assert_eq
from dask.dataframe.utils import assert_eq as ddf_assert_eq

from starmap import featurization2


@pytest.mark.smoke
def test_sequential(data_sequential):
    image, df_true, signal_true = data_sequential
    diameter = (9, 9, 9)
    minmass = 1000
    separation = (9, 9, 9)
    crop = (3, 3, 3)
    df, signal = featurization2.featurize(image, diameter, minmass, separation, crop)
    assert df.npartitions == 1
    ddf_assert_eq(df, df_true)
    da_assert_eq(signal.compute(), signal_true)


@pytest.mark.smoke
def test_combinatorial(data_combinatorial):
    image, df_true, signal_true, barcode_true, barcode2gene = data_combinatorial

    result = featurization2.featurize_combinatorial(
        image,
        diameter=(9, 9, 9),
        minmass=1000,
        separation=(9, 9, 9),
        crop=(3, 3, 3),
        barcode2gene=barcode2gene,
        confidence_threshold=5,
    )
    df, signal, barcode, confidences = dask.compute(*result)
    swap = np.argsort(df.index)  # True signals are in dataframe-order

    ddf_assert_eq(df, df_true)
    da_assert_eq(signal[swap], signal_true)
    da_assert_eq(barcode[swap], barcode_true)
    confidences_true = np.full((4, 2), np.inf)
    da_assert_eq(confidences[swap], confidences_true)


@pytest.mark.smoke
def test_combinatorial_xr(data_combinatorial):
    """Test featurization with xarray inputs."""
    image, df_true, signal_true, barcode_true, bc2g = data_combinatorial
    arr = xr.DataArray(
        image,
        dims=["round", "channel", "z", "y", "x"],
        coords={"round": [3, 4], "channel": [0, 2]},
        attrs={"resolution": [100, 100, 100]},
    )
    bc2g = xr.DataArray(bc2g, dims=["round0", "round1"])

    ddf, signal, barcode, confidence = featurization2.featurize_combinatorial_xr(
        arr,
        diameter_nm=900,
        minmass=1000,
        separation_nm=900,
        crop_nm=300,
        barcode_to_gene=bc2g,
        confidence_threshold=5,
    )
    ddf, signal, barcode, confidence = dask.compute(ddf, signal, barcode, confidence)
    dataset = xr.Dataset(
        {"signal": signal, "barcode": barcode, "confidence": confidence},
        coords={"feature": ddf.index},
    )

    ddf_assert_eq(ddf, df_true)

    coords = [("feature", df_true.index), ("round", [3, 4])]
    coords_all = coords + [("channel", [0, 2])]
    dataset_true = xr.Dataset(
        {
            "signal": xr.DataArray(signal_true, coords_all),
            "barcode": xr.DataArray(barcode_true, coords),
            "confidence": xr.DataArray(np.full((4, 2), np.inf), coords),
        }
    )
    xr.testing.assert_allclose(dataset.sortby("feature"), dataset_true)
