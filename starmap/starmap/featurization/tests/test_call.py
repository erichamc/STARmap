"""Tests for featurization.call."""
import itertools

import dask
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
from dask.dataframe.utils import assert_eq

from starmap.featurization import call


def df_prod_cols(prod_dct, **kwargs):
    product = itertools.product(*prod_dct.values())
    prod_data = np.array(list(product))
    df = pd.DataFrame(prod_data, columns=prod_dct.keys())
    for key, value in kwargs.items():
        df[key] = np.array(value).flatten()
    return df


@pytest.mark.smoke
def test_call_gene():
    """Basic tests of calling barcodes and genes from signal."""
    signal = [
        [[0.9, 0.1, 0], [0, 9, 1]],
        [[1.99, 1.01, 1], [-1, -0.9, -0.1]],
        [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
        [[1.0, 1.0, 1.0], [1, 9, 0.0]],
    ]
    signal_dct = {"feature": range(4), "round": range(2), "channel": range(3)}
    df_signal = df_prod_cols(signal_dct, signal=signal).set_index("feature")

    # Partition across round/channel, to check that all rounds/channels are
    # aggregated when determining barcodes.
    df_signal = df_signal.sort_values(["round", "channel"])
    df_signal = dd.from_pandas(df_signal, npartitions=6, sort=False)

    barcode_to_gene = {
        "00": "gene00",
        "01": "gene01",
        "02": "gene02",
        "10": "gene10",
        "11": "gene11",
        "12": "gene12",
        "20": "gene20",
        "21": "gene21",
        "22": "gene22",
    }
    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())

    conf_thresh = 5
    df_gene, df_barcode = call.call_gene(df_signal, barcode_to_gene, conf_thresh)
    df_gene, df_barcode = dask.compute(df_gene, df_barcode)

    data = {
        "gene": ["gene01", "gene02", "gene21", "nocall"],
        "num_bad_calls": [0, 0, 0, 0],
    }
    index = pd.Index([0, 1, 2, 3], name="feature")
    df_gene_expected = pd.DataFrame(data, index=index).astype(
        {"gene": gene_dtype, "num_bad_calls": np.int8}
    )
    assert_eq(df_gene, df_gene_expected)

    calls = [[0, 1], [0, 2], [2, 1], [0, 1]]
    confidences = [[10, 10], [20, 10], [np.inf, np.inf], [np.nan, 10]]
    expected_dct = {"feature": range(4), "round": range(2)}
    df_barcode_expected = df_prod_cols(expected_dct, call=calls, confidence=confidences)
    df_barcode_expected = df_barcode_expected.set_index("feature")
    df_barcode_expected = df_barcode_expected.astype(
        {"round": np.int8, "call": np.int8, "confidence": np.float32}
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
