"""Tests for featurization.detection."""
import pathlib

import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest

from starmap import featurization

TESTDATA = pathlib.Path(__file__).parent / "testdata"


@pytest.mark.smoke
def test_detect_features(image):
    ddf_merged = featurization.detect_features(
        image, diameter=11, minmass=1000, separation=11
    )
    df_actual = dd.concat(ddf_merged.flatten().tolist())

    fname_expected = TESTDATA / "detect_features.csv"

    # Uncomment to rewrite testdata.
    # df_actual.to_csv(fname_expected, float_format='%.2f')

    dtypes = {
        "z": np.float32,
        "y": np.float32,
        "x": np.float32,
        "z_chunk": np.float32,
        "y_chunk": np.float32,
        "x_chunk": np.float32,
        "mass": np.float32,
        "round_detected": np.int8,
        "channel_detected": np.int8,
    }

    df_expected = pd.read_csv(fname_expected, index_col=0, dtype=dtypes)
    # assert_eq(df_actual, df_expected, check_exact=False, atol=1)  # check_exact not working
    pd.testing.assert_frame_equal(
        df_actual.compute(), df_expected, check_exact=False, atol=0.01
    )
