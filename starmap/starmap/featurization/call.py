"""Algorithms for calling barcodes on measured signals of barcoded RNA dots."""

import dask.array as da
import numpy as np


def call(signal):
    """Calcualates confidences and barcodes for signals.

    Parameters
    ----------
    signal: array of shape (feature, round, channel)
        Measured signals for each feature, round, and channel.

    Returns
    -------
    barcode: int8 array of shape (feature, round)
        The channel with the highest signal for a given feature in a given round.
    confidence: float32 array of shape (feature, round)
        The confidence in the call.
    """
    # Array must have a single-chunk along the dimension being reduced.
    return da.apply_gufunc(call_chunk, '(i)->(),()', signal.rechunk({2: -1}), output_dtypes=(np.int8, np.float32))


def call_chunk(chunk):
    """Calculates barcodes and call confidences for a single chunk of data."""
    barcode = chunk.argmax(axis=-1).astype(np.int8)
    ordered = np.sort(chunk, axis=-1)
    normed = ordered[..., -2:] - ordered[..., [0]]  # Subtract the lowest signal.
    chastity = normed[..., 1] / (normed[..., 0] + normed[..., 1])  # highest / (highest + 2nd_highest)
    confidence = -10 * np.log10(1 - chastity)
    return barcode, confidence.astype(np.float32)
