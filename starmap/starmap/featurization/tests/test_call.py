"""Tests for featurization.call."""
import itertools

import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
from dask.dataframe.utils import assert_eq

from starmap.featurization import call


@pytest.mark.smoke
def test_call_gene():
    """Basic tests of calling barcodes and genes from signal."""
    signal = [  # 4 features x 2 rounds x 3 channels
        [[0.9, 0.1, 0], [0, 9, 1]],
        [[1.99, 1.01, 1], [-1, -0.9, -0.1]],
        [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
        [[1.0, 1.0, 1.0], [1, 9, 0.0]],
    ]
    data = np.array(list(itertools.product([20, 42, 90, 3], [0, 1], [0, 1, 2])))
    df_signal = pd.DataFrame(
        data[:, 1:], pd.Index(data[:, 0], name="feature"), ["round", "channel"]
    )
    df_signal["signal"] = np.array(signal).flatten()
    df_signal = df_signal.astype({"round": np.int8, "channel": np.int8})

    # Partition across round/channel.  This mimicks the true behavior, where the
    # feature is not sorted, and the same feature occurs in multiple partitions.
    # This tests that the aggregation across features occurs correctly, as using
    # a single partition would not test that aggregation was working.
    df_signal = df_signal.sort_values(["round", "channel"])
    df_signal = dd.from_pandas(df_signal, npartitions=6, sort=False)

    barcode_to_gene = {
        (0, 0): "geneA",
        (0, 1): "geneB",
        (0, 2): "geneC",
        (1, 1): "geneD",
        (1, 2): "geneE",
        (2, 0): "geneF",
        (2, 1): "geneG",
    }

    conf_thresh = 5
    df_gene, df_barcode = call.call_gene(df_signal, barcode_to_gene, conf_thresh)

    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())
    index = pd.Index([20, 42, 90], name="feature")
    df_gene_expected = pd.DataFrame(
        {
            "gene": pd.Series(["geneB", "geneC", "geneG"], index, gene_dtype),
            "num_bad_calls": np.int8(0),
        },
        index=index,
    )
    assert_eq(df_gene, df_gene_expected)

    df_barcode_expected = pd.DataFrame(
        {
            "round": np.array([0, 1, 0, 1, 0, 1, 0, 1], np.int8),
            "call": np.array([0, 1, 0, 2, 2, 1, -1, 1], np.int8),
            "confidence": np.array(
                [10, 10, 20, 10, np.inf, np.inf, np.nan, 10], np.float32
            ),
        },
        index=pd.Series([20, 20, 42, 42, 90, 90, 3, 3], name="feature"),
    )
    assert_eq(df_barcode, df_barcode_expected)


@pytest.mark.smoke
def test_combinatorial(comb_testdata):
    """Tests barcode calling on combinatorial test fixture."""
    df_signal = dd.from_pandas(comb_testdata.df_signal, npartitions=1)
    df_gene, df_barcode = call.call_gene(
        df_signal, comb_testdata.barcode_to_gene, confidence_threshold=5
    )
    assert_eq(df_gene, comb_testdata.df_gene)
    assert_eq(df_barcode, comb_testdata.df_barcode)
