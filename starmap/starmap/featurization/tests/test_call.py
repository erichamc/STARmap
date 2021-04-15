"""Tests for featurization.call."""
import dask.array as da
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("chunks,blocks_expected", [(-1, 1), ((2, 1, 1), 2)])
def test_call_gene(chunks, blocks_expected):
    """Basic tests of calling barcodes and genes from signal."""
    signal = [
        [[0.9, 0.1, 0], [0, 9, 1]],
        [[1.99, 1.01, 1], [-1, -0.9, -0.1]],
        [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
        [[1.0, 1.0, 1.0], [1, 9, 0.0]],
    ]
    signal = da.asarray(signal, chunks=chunks)
    barcode_to_gene = [
        ["gene00", "gene01", "gene02"],
        ["gene10", "gene11", "gene12"],
        ["gene20", "gene21", "gene22"],
    ]

    genes, barcodes, confidences = featurization.call_gene(signal, barcode_to_gene)

    assert genes.numblocks[0] == signal.numblocks[0]
    assert_eq(genes, ["gene01", "gene02", "gene21", "nocall"])

    assert barcodes.numblocks[0] == signal.numblocks[0]
    assert barcodes.dtype == np.int8
    assert_eq(barcodes, [[0, 1], [0, 2], [2, 1], [-1, 1]])

    assert confidences.numblocks[0] == signal.numblocks[0]
    assert confidences.dtype == np.float32
    assert_eq(
        confidences,
        np.array([[10, 10], [20, 10], [np.inf, np.inf], [np.nan, 10]]),
        equal_nan=True,
    )


@pytest.mark.smoke
def test_combinatorial(data_combinatorial):
    """Tests barcode calling on combinatorial test fixture."""
    _, df_expected, signal, barcode2gene = data_combinatorial
    genes, barcodes, confidences = featurization.call_gene(signal, barcode2gene)

    assert genes.numblocks[0] == signal.numblocks[0]
    assert_eq(genes, df_expected["gene"].values)

    assert barcodes.numblocks[0] == signal.numblocks[0]
    assert barcodes.dtype == np.int8
    assert_eq(barcodes, [[0, 1], [0, 0], [1, 0], [1, 1]])

    assert confidences.numblocks[0] == signal.numblocks[0]
    assert confidences.dtype == np.float32
    assert_eq(confidences, np.full((4, 2), np.inf, dtype=np.float32))
