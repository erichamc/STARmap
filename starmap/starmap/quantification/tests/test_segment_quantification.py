"""Tests for analysis.py"""

import dask
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from dask.dataframe.utils import assert_eq

from starmap import quantification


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
    mask_nucleus = np.array(mask_nucleus, dtype=np.int32)
    mask_cell = np.array(mask_cell, dtype=np.int32)

    coords = {
        "round": [2, 3],
        "channel": [0, 1, 3],
        "z": range(12),
        "encoding": (("round", "channel"), [["A", "B", "C"], ["D", "E", "F"]]),
    }
    image = xr.DataArray(image, dims=["round", "channel", "z"], coords=coords)
    mask_nucleus = xr.DataArray(mask_nucleus, dims=["z"])
    mask_cell = xr.DataArray(mask_cell, dims=["z"])

    ddf_com, ddf_signal = quantification.quantify_segments(
        image, mask_nucleus, mask_cell, skip_encodings={"B"}
    )

    df_signal_expected = pd.concat(
        [
            make_df("nucleus", 4, [4, 1, 6, 3, 5]),
            make_df("cell", 8, [12, 5, 13, 6, 10]),
            make_df("cell_body", 8, [8, 4, 7, 3, 5]),
        ]
    )
    assert_eq(ddf_signal, df_signal_expected)

    seg_idx = pd.Int64Index([4, 8, 8], name="segment")
    kind_idx = pd.CategoricalIndex(
        ["nucleus", "cell", "cell_body"], dtype=quantification.KIND_DTYPE, name="kind"
    )
    index = pd.MultiIndex.from_arrays([seg_idx, kind_idx])
    df_com_expected = pd.DataFrame(
        {
            "count": np.array([1, 3, 2], dtype=np.int32),
            "com_0": np.array([2.0, 2.0, 2.0], dtype=np.float32),
        },
        index=index,
    )
    assert_eq(ddf_com, df_com_expected)


def make_df(kind, segment, total):
    seg_idx = pd.Int64Index([segment], name="segment")
    kind_idx = pd.CategoricalIndex([kind], dtype=quantification.KIND_DTYPE, name="kind")
    rnd_idx = pd.Index([2, 2, 3, 3, 3], dtype=np.int8, name="round")
    chn_idx = pd.Index([0, 3, 0, 1, 3], dtype=np.int8, name="channel")
    index = pd.MultiIndex.from_arrays(
        [seg_idx.repeat(5), kind_idx.repeat(5), rnd_idx, chn_idx]
    )
    return pd.DataFrame({"sum": np.array(total, dtype=np.float32)}, index=index)


@pytest.mark.bigdata
@pytest.mark.slow(reason="20 seconds")
def test_benchmark(benchmark, testdata_big):
    """
    ------------------------------------------------ benchmark: 1 tests -----------------------------------------------
    Name (time in s)               Min      Max     Mean  StdDev   Median     IQR  Outliers     OPS  Rounds  Iterations
    -------------------------------------------------------------------------------------------------------------------
    test_analyze_benchmark     16.1210  16.2232  16.1502  0.0415  16.1349  0.0338       1;1  0.0619       5           1
    -------------------------------------------------------------------------------------------------------------------
    """
    from starmap import storage

    # Read data into memory.
    data_dir = testdata_big / "analysis_benchmark" / "data"
    data = storage.read_array(str(data_dir / "data_reg"))
    nuc = storage.read_array(str(data_dir / "mask_nuc")).squeeze()
    cell = storage.read_array(str(data_dir / "mask_cell")).squeeze()
    data, nuc, cell = dask.compute(data, nuc, cell)

    # Setup dask graph
    df_com, df_signal = quantification.quantify_segments(data, nuc, cell)

    # Run the benchmark on just the in-memory computation.  The main task is
    # a single chunk, but there are other tasks that will computed on other
    # threads.  For a fair benchmark, use dask's single-threaded synchronous
    # scheduler.
    with dask.config.set(scheduler="synchronous"):
        df_com, df_signal = benchmark(dask.compute, df_com, df_signal)

    expected_dir = testdata_big / "analysis_benchmark" / "expected"

    # df_com.to_parquet(expected_dir / "com.parquet")
    # df_signal.to_parquet(expected_dir / "signal.parquet")

    df_com_expected = pd.read_parquet(expected_dir / "com.parquet")
    df_signal_expected = pd.read_parquet(expected_dir / "signal.parquet")

    pd.testing.assert_frame_equal(df_com, df_com_expected)
    pd.testing.assert_frame_equal(df_signal, df_signal_expected)
