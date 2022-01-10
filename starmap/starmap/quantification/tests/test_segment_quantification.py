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


@pytest.mark.smoke
def test_com_benchmark(benchmark, testdata, testdata_big):
    """
    -------------------------------------------- benchmark: 1 tests -------------------------------------------
    Name (time in s)          Min     Max    Mean  StdDev  Median     IQR  Outliers     OPS  Rounds  Iterations
    -----------------------------------------------------------------------------------------------------------
    test_com_benchmark     1.4434  1.4598  1.4533  0.0066  1.4524  0.0095       1;0  0.6881       5           1
    -----------------------------------------------------------------------------------------------------------
    """
    nuc = storage.read_array(str(testdata_big / "nucleus"))
    cell = storage.read_array(str(testdata_big / "cell"))

    # Setup dask graph
    ddf = quantification.quantify_com(nuc, cell)

    (df,) = benchmark(dask.compute, ddf)

    df_expected = pd.read_parquet(testdata / "com.parquet")
    pd.testing.assert_frame_equal(df, df_expected)


@pytest.mark.smoke
def test_signal_benchmark(benchmark, testdata, testdata_big):
    """
    -------------------------------------------------- benchmark: 1 tests --------------------------------------------------
    Name (time in ms)              Min       Max      Mean   StdDev    Median      IQR  Outliers     OPS  Rounds  Iterations
    ------------------------------------------------------------------------------------------------------------------------
    test_signal_benchmark     576.7428  622.7488  591.4016  18.5054  582.6236  19.9818       1;0  1.6909       5           1
    ------------------------------------------------------------------------------------------------------------------------
    """
    data = storage.read_array(str(testdata_big / "data"))
    nuc = storage.read_array(str(testdata_big / "nucleus"))
    cell = storage.read_array(str(testdata_big / "cell"))

    # Setup dask graph
    ddf = quantification.quantify_signal(data, nuc, cell)

    (df,) = benchmark(dask.compute, ddf)

    df_expected = pd.read_parquet(testdata / "signal.parquet")
    pd.testing.assert_series_equal(df, df_expected["sum"])


@pytest.mark.smoke
@pytest.mark.gpu
def test_analyze_com_mask_zeros():
    """Verify the code does not crash when mask is all zeros."""
    from starmap.quantification import segment_quantification
    import cupy as cp

    segment_quantification.analyze_com_mask(cp.zeros((5, 5, 5)), [0, 0, 0])


@pytest.mark.smoke
@pytest.mark.gpu
def test_analyze_com_mask_constant():
    """Verify the code does not crash when mask is all non-zero."""
    from starmap.quantification import segment_quantification
    import cupy as cp

    segment_quantification.analyze_com_mask(cp.ones((5, 5, 5)), [0, 0, 0])
