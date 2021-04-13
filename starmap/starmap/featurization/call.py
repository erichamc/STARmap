"""Algorithms for calling barcodes on measured signals of barcoded RNA dots."""

import dask.array as da
import numpy as np


def call_gene(signal, barcode_to_gene):
    """Calcualates confidences and barcodes for signals.

    Parameters
    ----------
    signal: array of shape (nfeature, nround, nchannel)
        Measured signals for each feature, round, and channel.
    barcode_to_gene: array with ndim=nround
        Mapping from barcode, as sequence of indices, to gene name

    Returns
    -------
    genes: array of shape (nfeature,) with same type as barcode_to_gene
        Gene call per feature.
    barcodes: int8 array of shape (nfeature, nround)
        The channel with the highest signal for a given feature in a given round.
    confidences: float32 array of shape (nfeature, nround)
        The confidence in the call.
    """
    # Array must have a single-chunk along the dimension being reduced.
    signal = da.asarray(signal).rechunk({1: -1, 2: -1})
    barcode_to_gene = np.asarray(barcode_to_gene)
    # Specifying *both* meta and dtypes avoids output inference by dask library.
    dtypes = (barcode_to_gene.dtype, np.int8, np.float32)
    meta = tuple(np.empty(0, dtype=d) for d in dtypes)
    return da.apply_gufunc(
        call_gene_chunk,
        "(i,j)->(),(i),(i)",
        signal,
        output_dtypes=dtypes,
        meta=meta,
        barcode_to_gene=barcode_to_gene,
    )


def call_gene_chunk(chunk, barcode_to_gene):
    """Calculates barcodes and call confidences for a single chunk of data."""
    ordered = np.sort(chunk, axis=-1)
    normed = ordered[..., -2:] - ordered[..., [0]]  # Subtract the lowest signal.

    # OK to divide by zero (inf) or 0/0 (nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        # highest / (highest + 2nd_highest)
        chastities = normed[..., 1] / (normed[..., 0] + normed[..., 1])
        confidences = -10 * np.log10(1 - chastities)

    barcodes = chunk.argmax(axis=-1)
    genes = barcode_to_gene[tuple(x for x in barcodes.T)]

    # Check for nan.  Note that np.inf is *not* nan.
    # nan = 0/0 is no call
    # inf = 1/0 is still a valid call
    no_call = np.isnan(confidences)
    barcodes = np.where(no_call, -1, barcodes)  # Set call for no-call round to -1
    genes = np.where(
        np.any(no_call, axis=1), "nocall", genes
    )  # Set gene for no-call feature to 'nocall'

    return genes, barcodes.astype(np.int8), confidences.astype(np.float32)
