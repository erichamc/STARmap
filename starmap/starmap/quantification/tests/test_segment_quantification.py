"""Tests for analysis.py"""

import dask
import numpy as np
import pandas as pd
import pytest

from dask.dataframe.utils import assert_eq

from starmap import quantification, storage


@pytest.fixture
def image():
    image = [
        [
            [0, 3, 4, 5, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 2, 2, 3, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 2, 1, 2, 0, 0, 0, 0, 0, 0, 0, 0],
        ],
        [
            [0, 5, 6, 2, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 2, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 4, 5, 1, 0, 0, 0, 0, 0, 0, 0, 0],
        ],
    ]
    return np.array(image, np.uint16)


@pytest.fixture
def nucleus():
    return np.array([0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0], np.uint32)


@pytest.fixture
def cell():
    return np.array([0, 8, 8, 8, 0, 0, 0, 0, 0, 0, 0, 0], np.uint32)


@pytest.mark.smoke
def test_quantify_com(nucleus, cell):
    ddf = quantification.quantify_com(nucleus, cell)
    df_expected = pd.DataFrame(
        {
            "segment": np.array([4, 8, 8], np.int64),
            "kind": ["nucleus", "cell", "cell_body"],
            "count": np.array([1, 3, 2], dtype=np.int32),
            "com_0": np.array([2.0, 2.0, 2.0], dtype=np.float32),
        }
    )
    df_expected = df_expected.astype({"kind": quantification.KIND_DTYPE})
    df_expected.set_index(["kind", "segment"], inplace=True)
    assert_eq(ddf, df_expected)


@pytest.mark.smoke
def test_quantify_signal(image, nucleus, cell):
    ddf = quantification.quantify_signal(image, nucleus, cell)

    df_expected = pd.concat(
        [
            make_df("nucleus", 4, [4, 2, 1, 6, 3, 5]),
            make_df("cell", 8, [12, 7, 5, 13, 6, 10]),
            make_df("cell_body", 8, [8, 5, 4, 7, 3, 5]),
        ],
        ignore_index=True,
    )
    df_expected.set_index(["kind", "round", "channel", "segment"], inplace=True)
    df_expected = df_expected["sum"]
    assert_eq(ddf, df_expected)


def make_df(kind, segment, total):
    return pd.DataFrame(
        {
            "segment": np.int64(segment),
            "kind": kind,
            "round": np.array([0, 0, 0, 1, 1, 1], np.int8),
            "channel": np.array([0, 1, 2, 0, 1, 2], np.int8),
            "sum": np.asarray(total, dtype=np.float32),
        },
    ).astype({"kind": quantification.KIND_DTYPE})


@pytest.mark.slow(reason="10 seconds")
def test_com_benchmark(benchmark, testdata_big):
    """
    -------------------------------------------- benchmark: 1 tests -------------------------------------------
    Name (time in s)          Min     Max    Mean  StdDev  Median     IQR  Outliers     OPS  Rounds  Iterations
    -----------------------------------------------------------------------------------------------------------
    test_com_benchmark     8.6770  8.7183  8.6952  0.0152  8.6909  0.0171       2;0  0.1150       5           1
    -----------------------------------------------------------------------------------------------------------
    """
    data_dir = testdata_big / "quantification"

    nuc = storage.read_array(str(data_dir / "nucleus"))
    cell = storage.read_array(str(data_dir / "cell"))

    # Setup dask graph
    ddf = quantification.quantify_com(nuc, cell)

    (df,) = benchmark(dask.compute, ddf)

    df_expected = pd.read_parquet(data_dir / "com.parquet")
    pd.testing.assert_frame_equal(df, df_expected)


@pytest.mark.slow(reason="10 seconds")
def test_signal_benchmark(benchmark, testdata_big):
    """
    --------------------------------------------- benchmark: 1 tests ---------------------------------------------
    Name (time in s)             Min     Max    Mean  StdDev  Median     IQR  Outliers     OPS  Rounds  Iterations
    --------------------------------------------------------------------------------------------------------------
    test_signal_benchmark     6.9290  6.9517  6.9426  0.0097  6.9480  0.0149       1;0  0.1440       5           1
    --------------------------------------------------------------------------------------------------------------
    """
    data_dir = testdata_big / "quantification"

    data = storage.read_array(str(data_dir / "data"))
    nuc = storage.read_array(str(data_dir / "nucleus"))
    cell = storage.read_array(str(data_dir / "cell"))

    # Setup dask graph
    ddf = quantification.quantify_signal(data, nuc, cell)

    (df,) = benchmark(dask.compute, ddf)

    df_expected = pd.read_parquet(data_dir / "signal.parquet")
    pd.testing.assert_series_equal(df, df_expected["sum"])
