"""Tests for test_call.py."""
import dask.array as da
from dask.array.utils import assert_eq
import numpy as np

from starmap import featurization

def test_call_gene():
    """Basic tests of calling barcodes and genes from signal."""
    signal = [
        [[0.9, 0.1, 0], [0, 9, 1]],
        [[1.99, 1.01, 1], [-1, -0.9, -0.1]],
        [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
    ]
    barcode_to_gene = [
        ['gene00', 'gene01', 'gene02'],
        ['gene10', 'gene11', 'gene12'],
        ['gene20', 'gene21', 'gene22'],
    ]

    genes, barcodes, confidences = featurization.call_gene(signal, barcode_to_gene)
    assert_eq(genes, ['gene01', 'gene02', 'gene21'])
    assert_eq(barcodes, [[0, 1], [0, 2], [2, 1]])
    assert_eq(confidences, [[10, 10], [20, 10], [np.inf, np.inf]])

    # Check that arbitrary chunking does not affect results.
    signal = da.asarray(signal, chunks=(2, 1, 1))
    genes, barcodes, confidences = featurization.call_gene(signal, barcode_to_gene)
    assert_eq(genes, ['gene01', 'gene02', 'gene21'])
    assert_eq(barcodes, [[0, 1], [0, 2], [2, 1]])
    assert_eq(confidences, [[10, 10], [20, 10], [np.inf, np.inf]])
