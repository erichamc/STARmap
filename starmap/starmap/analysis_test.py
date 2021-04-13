"""Tests for analysis.py"""

import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from starmap import analysis, storage


@pytest.fixture(autouse=True)
def dask_synchronous():
    with dask.config.set(scheduler="synchronous"):
        yield


COORDS = {
    "round": range(2),
    "channel": range(3),
    "encoding": (
        ("round", "channel"),
        [["stain0", "stain1", "stain2"], ["stain3", "stain4", "stain5"]],
    ),
}


@pytest.mark.smoke
def test_analyze():
    image = np.zeros((2, 3, 12))
    image[0, 0, 1:4] = (3, 4, 5)
    image[0, 1, 1:4] = (2, 2, 3)
    image[0, 2, 1:4] = (2, 1, 2)
    image[1, 0, 1:4] = (5, 6, 2)
    image[1, 1, 1:4] = (2, 3, 1)
    image[1, 2, 1:4] = (4, 5, 1)
    image[:, 0] += 35
    image[:, 1] += 100
    image[:, 2] += 100
    data = xr.DataArray(
        da.asarray(image), dims=["round", "channel", "z"], coords=COORDS
    )

    mask_nucleus = np.zeros((1, 1, 12), dtype=np.int64)
    mask_nucleus[0, 0, 2:3] = 4
    mask_nucleus = xr.DataArray(
        da.asarray(mask_nucleus), dims=["round", "channel", "z"]
    )

    mask_cell = np.zeros((1, 1, 12), dtype=np.int64)
    mask_cell[0, 0, 1:4] = 8
    mask_cell = xr.DataArray(da.asarray(mask_cell), dims=["round", "channel", "z"])

    frame_signal, frame_stats = analysis.analyze(
        data, mask_nucleus, mask_cell, analyze_levels=[3]
    )
    frame_signal, frame_stats = dask.compute(frame_signal, frame_stats)

    frame_signal = frame_signal.reset_index().set_index(
        ["kind", "label", "level", "round", "channel"]
    )

    def make_df(kind, label, level, count_data, sum_data):
        df = pd.DataFrame(
            {
                "kind": kind,
                "label": label,
                "level": level,
                "count": pd.Series(count_data, dtype=np.int32),
                "sum": pd.Series(sum_data, dtype=np.float32),
                "round": np.array([0, 0, 0, 1, 1, 1], dtype=np.int64),
                "channel": np.array([0, 1, 2, 0, 1, 2], dtype=np.int64),
                "encoding": [
                    "stain0",
                    "stain1",
                    "stain2",
                    "stain3",
                    "stain4",
                    "stain5",
                ],
            }
        )
        # level_dtype = pd.CategoricalDtype([3]])
        level_dtype = np.int16
        df = df.astype({"kind": analysis.KIND_DTYPE, "level": level_dtype})
        return df.set_index(["kind", "label", "level", "round", "channel"])

    frame_signal_expected = pd.concat(
        [
            make_df("nucleus", 4, 0, [1, 1, 1, 1, 1, 1], [4, 2, 1, 6, 3, 5]),
            make_df("nucleus", 4, 3, [1, 0, 0, 1, 0, 1], [4, 0, 0, 6, 0, 5]),
            make_df("cell", 8, 0, [3, 3, 3, 3, 3, 3], [12, 7, 5, 13, 6, 10]),
            make_df("cell", 8, 3, [2, 0, 0, 2, 0, 2], [9, 0, 0, 11, 0, 9]),
            make_df("cell_body", 8, 0, [2, 2, 2, 2, 2, 2], [8, 5, 4, 7, 3, 5]),
            make_df("cell_body", 8, 3, [1, 0, 0, 1, 0, 1], [5, 0, 0, 5, 0, 4]),
        ]
    )
    pd.testing.assert_frame_equal(frame_signal, frame_signal_expected, check_like=True)

    def make_df2(data):
        df = pd.DataFrame(data)
        df = df.astype(
            {
                "kind": analysis.KIND_DTYPE,
                "count": np.int32,
                "weight": np.float32,
                "com_0": np.float32,
            }
        )
        return df.set_index(["kind", "label"])

    frame_stats_expected = pd.concat(
        [
            make_df2(
                {
                    "kind": "nucleus",
                    "label": 4,
                    "count": [1],
                    "weight": [1.0],
                    "com_0": [2.0],
                }
            ),
            make_df2(
                {
                    "kind": "cell",
                    "label": 8,
                    "count": [3],
                    "weight": [3.0],
                    "com_0": [2.0],
                }
            ),
        ]
    )
    pd.testing.assert_frame_equal(frame_stats, frame_stats_expected, check_like=True)


@pytest.mark.bigdata
def test_analyze_benchmark(benchmark, testdata_big):
    # Read data into memory.
    data_dir = testdata_big / "analysis_benchmark" / "data"
    data = storage.read_array(str(data_dir / "data_reg"))
    nuc = storage.read_array(str(data_dir / "mask_nuc"))
    cell = storage.read_array(str(data_dir / "mask_cell"))
    data, nuc, cell = dask.compute(data, nuc, cell)

    # Setup dask graph
    df_signal, df_stats = analysis.analyze(data, nuc, cell)

    df_signal, df_stats = benchmark(dask.compute, df_signal, df_stats)

    expected_dir = testdata_big / "analysis_benchmark" / "expected"

    # df_signal.to_parquet(expected_dir / 'signal.parquet')
    # df_stats.to_parquet(expected_dir/ 'stats.parquet')

    df_signal_expected = pd.read_parquet(expected_dir / "signal.parquet")
    df_stats_expected = pd.read_parquet(expected_dir / "stats.parquet")

    pd.testing.assert_frame_equal(df_signal, df_signal_expected, check_like=True)
    pd.testing.assert_frame_equal(df_stats, df_stats_expected, check_like=True)
