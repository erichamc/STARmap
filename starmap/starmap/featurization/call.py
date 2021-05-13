"""Algorithms for calling barcodes on measured signals of barcoded RNA dots."""
import dask
import dask.dataframe as dd
import numpy as np
import pandas as pd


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
    # The partitions are by round/channel, and barcodes need to be called per feature.
    # The simplest way to accomplish this is to repartition to a single partition, if
    # memory permits.
    # If memory becomes an issue, a full sort needs to be triggered by removing and re-adding
    # the feature index; and the delayed call needs to be applied per-partition.
    ddf_signal = ddf_signal.repartition(npartitions=1)

    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())
    ddf_gene_delayed, ddf_barcode_delayed = dask.delayed(call_gene_partition, nout=2)(
        ddf_signal,
        barcode_to_gene=barcode_to_gene,
        gene_dtype=gene_dtype,
        confidence_threshold=confidence_threshold,
    )

    meta_gene = dd.utils.make_meta(
        [("gene", gene_dtype), ("num_bad_calls", np.int8)],
        index=pd.Int64Index([0], name="feature"),
    )
    ddf_gene = dd.from_delayed(ddf_gene_delayed, meta=meta_gene)
    ddf_barcode = dd.from_delayed(ddf_barcode_delayed, meta=META_BARCODE)

    return ddf_gene, ddf_barcode


def call_gene_partition(df, barcode_to_gene, gene_dtype, confidence_threshold):
    """Calculates barcodes and call confidences for a single partition of data."""
    # Use xarray here for convenience.  It allows the creation of a labelled array for
    # easy base calling and confidence calculations.  The array coordinates also track
    # the original round and channel numbers of the dataset.
    signal = df.set_index(["round", "channel"], append=True).to_xarray()["signal"]

    features = pd.Index(signal["feature"].values, name="feature")
    rounds = pd.Index(signal["round"].values, name="round")

    ordered = np.sort(signal, axis=-1)
    normed = ordered[..., -2:] - ordered[..., [0]]  # Subtract the lowest signal.

    # OK to divide by zero (inf) or 0/0 (nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        # highest / (highest + 2nd_highest)
        chastities = normed[..., 1] / (normed[..., 0] + normed[..., 1])
        confidences = -10 * np.log10(1 - chastities)
    confidences = confidences.astype(np.float32)
    nbad_calls = np.count_nonzero(confidences < confidence_threshold, axis=1)
    nbad_calls = nbad_calls.astype(np.int8)

    # Check for nan.  Note that np.inf is *not* nan.
    # nan = 0/0 is no call
    # inf = 1/0 is still a valid call
    no_call = np.isnan(confidences)

    argmax = signal.argmax(["channel"])
    calls = signal["channel"].isel(argmax).astype(np.int8)
    calls = np.where(no_call, -1, calls)  # Invalid calls get -1
    genes = [barcode_to_gene.get(tuple(row)) for row in calls]

    df_gene = pd.DataFrame({"gene": genes, "num_bad_calls": nbad_calls}, index=features)
    df_gene = df_gene.astype({"gene": gene_dtype})
    df_gene = df_gene.dropna()

    df_barcode = pd.DataFrame(
        {"call": calls.flatten(), "confidence": confidences.flatten()},
        index=pd.MultiIndex.from_product([features, rounds]),
    )
    df_barcode = df_barcode.reset_index(level="round").astype({"round": np.int8})

    return df_gene, df_barcode
