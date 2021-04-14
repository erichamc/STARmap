"""Tests for featurization.detection."""
import dask.dataframe as dd
import pytest
from dask.dataframe.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize(
    "use_chunks, depth", [(False, None), (False, (9, 9, 9)), (True, (9, 9, 9))]
)
def test_detect_features(image, df_detect, use_chunks, depth):
    if use_chunks:
        image = image.rechunk({2: 25, 3: 25, 4: 25})
        df_detect.loc[df_detect["z_chunk"] > 25, "z_chunk"] -= 25
        df_detect.loc[df_detect["y_chunk"] > 25, "y_chunk"] -= 25
        df_detect.loc[df_detect["x_chunk"] > 25, "x_chunk"] -= 25

    ddf_array = featurization.detect_features(
        image, diameter=(9, 9, 9), minmass=1000, separation=(9, 9, 9), depth=depth
    )
    assert ddf_array.shape == image.numblocks[2:]
    df_actual = dd.concat(ddf_array.flatten().tolist()).compute()
    df_actual = df_actual.sort_values(
        ["round_detected", "channel_detected", "z", "y", "x"]
    )
    df_actual = df_actual.reset_index(drop=True)
    assert_eq(df_actual, df_detect)
