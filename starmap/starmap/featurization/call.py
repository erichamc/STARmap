"""Algorithms for calling barcodes on measured signals of barcoded RNA dots."""
import dask
import dask.dataframe as dd
import numpy as np
import pandas as pd
import xarray as xr


META_BARCODE = dd.utils.make_meta(
    [("round", np.int8), ("call", np.int8), ("confidence", np.float32)],
    index=pd.Int64Index([0], name="feature"),
)


def call_gene(ddf_signal, barcode_to_gene, confidence_threshold):
    """Calcualates confidences and barcodes for signals.

    Parameters
    ----------
    ddf_signal: dask.DataFrame
        Measured signals for each feature, round, and channel.
        Index should be "feature"
        Columns should be "round", "channel", "signal"
    barcode_to_gene: dict
        Mapping from barcode, a string of channel integers, to gene name
    confidence_threshold: float
        Minimum confidence for a base call to be declared a good

    Returns
    -------
    ddf_gene: dask.DataFrame
        Gene call per feature.
        Index is "feature"
        Columns are "gene", "num_bad_calls"
    ddf_barcode: dask.DataFrame
        Base call per feature-round.
        Index is "feature"
        Columns are "round", "call", "confidence"
    """
    ddf_gene_list = []
    ddf_barcode_list = []

    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())

    for df_partition in ddf_signal.to_delayed():
        df_gene_d, df_barcode_d = dask.delayed(call_gene_partition, nout=2)(
            df_partition,
            barcode_to_gene=barcode_to_gene,
            gene_dtype=gene_dtype,
            confidence_threshold=confidence_threshold,
        )
        ddf_gene_list.append(df_gene_d)
        ddf_barcode_list.append(df_barcode_d)

    meta_gene = dd.utils.make_meta(
        [("gene", gene_dtype), ("num_bad_calls", np.int8)],
        index=pd.Int64Index([0], name="feature"),
    )
    ddf_gene = dd.from_delayed(ddf_gene_list, meta=meta_gene)
    ddf_barcode = dd.from_delayed(ddf_barcode_list, meta=META_BARCODE)

    return ddf_gene, ddf_barcode


def call_gene_partition(df, barcode_to_gene, gene_dtype, confidence_threshold):
    """Calculates barcodes and call confidences for a single partition of data."""
    signal = df.set_index(["round", "channel"], append=True).to_xarray()["signal"]

    ordered = np.sort(signal, axis=-1)
    normed = ordered[..., -2:] - ordered[..., [0]]  # Subtract the lowest signal.

    # OK to divide by zero (inf) or 0/0 (nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        # highest / (highest + 2nd_highest)
        chastities = normed[..., 1] / (normed[..., 0] + normed[..., 1])
        confidences = -10 * np.log10(1 - chastities)
    confidences = confidences.astype(np.float32)
    nbad_calls = np.count_nonzero(confidences < confidence_threshold, axis=1)

    # Check for nan.  Note that np.inf is *not* nan.
    # nan = 0/0 is no call
    # inf = 1/0 is still a valid call
    no_call = np.isnan(confidences)

    calls = signal.argmax("channel").astype(np.int8)

    calls_str = np.char.mod("%d", calls)  # Convert to string
    calls_str = np.where(no_call, "X", calls)  # Invalid calls get an "X"
    genes = np.array([barcode_to_gene.get("".join(row)) for row in calls_str])

    features = signal["feature"].values
    rounds = signal["round"].values

    df_gene = pd.DataFrame({"gene": genes, "num_bad_calls": nbad_calls}, index=features)
    df_gene = df_gene.astype({"gene": gene_dtype})
    df_gene.index.name = "feature"

    coords = [("feature", features), ("round", rounds)]
    calls_xr = xr.DataArray(calls, coords=coords)
    confidences_xr = xr.DataArray(confidences, coords=coords)
    dataset = xr.Dataset({"call": calls_xr, "confidence": confidences_xr})
    df_barcode = dataset.to_dataframe()
    df_barcode = df_barcode.reset_index(level="round").astype({"round": np.int8})

    return df_gene, df_barcode
