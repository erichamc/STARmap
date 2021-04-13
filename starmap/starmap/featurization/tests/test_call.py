"""Tests for featurization.call."""
import dask
import dask.array as da
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("chunks", [None, (2, 1, 1)])
def test_call_gene(chunks):
    """Basic tests of calling barcodes and genes from signal."""
    signal = [
        [[0.9, 0.1, 0], [0, 9, 1]],
        [[1.99, 1.01, 1], [-1, -0.9, -0.1]],
        [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
        [[1.0, 1.0, 1.0], [1, 9, 0.0]],
    ]
    barcode_to_gene = [
        ["gene00", "gene01", "gene02"],
        ["gene10", "gene11", "gene12"],
        ["gene20", "gene21", "gene22"],
    ]

    if chunks is not None:
        signal = da.asarray(signal, chunks=chunks)
    result = featurization.call_gene(signal, barcode_to_gene)
    genes, barcodes, confidences = dask.compute(*result)
    assert_eq(genes, ["gene01", "gene02", "gene21", "nocall"])
    assert_eq(barcodes, [[0, 1], [0, 2], [2, 1], [-1, 1]])
    assert_eq(
        confidences,
        np.array(
            [[10, 10], [20, 10], [np.inf, np.inf], [np.nan, 10]], dtype=np.float32
        ),
        equal_nan=True,
    )
