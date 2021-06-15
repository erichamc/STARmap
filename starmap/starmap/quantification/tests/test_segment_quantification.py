"""Tests for analysis.py"""

import dask
import numpy as np
import pandas as pd
import pytest

from dask.dataframe.utils import assert_eq

from starmap import quantification, storage

KIND_DTYPE = quantification.KIND_DTYPE


@pytest.fixture(autouse=True)
def dask_sync():
    with dask.config.set(scheduler="synchronous"):
        yield


@pytest.mark.smoke
def test_quantify_segments():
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
    mask_nucleus = [0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    mask_cell = [0, 8, 8, 8, 0, 0, 0, 0, 0, 0, 0, 0]

    image = np.array(image, dtype=np.uint16)
    mask_nucleus = np.array(mask_nucleus, dtype=np.uint32)
    mask_cell = np.array(mask_cell, dtype=np.uint32)

    ddf_com, ddf_signal = quantification.quantify_segments(
        image, mask_nucleus, mask_cell, skip={(0, 1)}
    )

    df_signal_expected = pd.concat(
        [
            make_df("nucleus", 4, [4, 1, 6, 3, 5]),
            make_df("cell", 8, [12, 5, 13, 6, 10]),
            make_df("cell_body", 8, [8, 4, 7, 3, 5]),
        ],
        ignore_index=True,
    )
    assert_eq(ddf_signal, df_signal_expected)

    df_com_expected = pd.DataFrame(
        {
            "segment": np.array([4, 8, 8], np.int64),
            "kind": ["nucleus", "cell", "cell_body"],
            "count": np.array([1, 3, 2], dtype=np.int32),
            "com_0": np.array([2.0, 2.0, 2.0], dtype=np.float32),
        },
    ).astype({"kind": KIND_DTYPE})
    assert_eq(ddf_com, df_com_expected)


def make_df(kind, segment, total):
    return pd.DataFrame(
        {
            "segment": np.int64(segment),
            "kind": kind,
            "round": np.array([0, 0, 1, 1, 1], np.int8),
            "channel": np.array([0, 2, 0, 1, 2], np.int8),
            "sum": np.asarray(total, dtype=np.float32),
        },
    ).astype({"kind": KIND_DTYPE})


@pytest.mark.slow(reason="20 seconds")
def test_benchmark(benchmark, testdata_big):
    """
    ------------------------------------------------ benchmark: 1 tests -----------------------------------------------
    Name (time in s)               Min      Max     Mean  StdDev   Median     IQR  Outliers     OPS  Rounds  Iterations
    -------------------------------------------------------------------------------------------------------------------
    test_analyze_benchmark     16.1210  16.2232  16.1502  0.0415  16.1349  0.0338       1;1  0.0619       5           1
    -------------------------------------------------------------------------------------------------------------------
    """
    data_dir = testdata_big / "quantification"

    data = storage.read_array(str(data_dir / "data"))
    nuc = storage.read_array(str(data_dir / "nucleus"))
    cell = storage.read_array(str(data_dir / "cell"))

    # Setup dask graph
    df_com, df_signal = quantification.quantify_segments(data, nuc, cell)

    # The autouse fixture forces this to run single-threaded, for fair benchmarking.
    df_com, df_signal = benchmark(dask.compute, df_com, df_signal)

    df_com_expected = pd.read_parquet(data_dir / "com.parquet")
    df_signal_expected = pd.read_parquet(data_dir / "signal.parquet")

    pd.testing.assert_frame_equal(df_com, df_com_expected)
    pd.testing.assert_frame_equal(df_signal, df_signal_expected)
