"""Analysis methods for calculating amount of signal that carries over round-to-round."""
import logging

import numpy as np
import pandas as pd
import scipy.stats

logger = logging.getLogger(__name__)


class CarryOverError(Exception):
    """Problem occurred during calculation or application of carry over correction."""


def prefilter(df_coords, df_signal, df_segment_join):
    """Filter for isolated dots and only measurements from same channel as detection.

    Coordinate and signal data can be large dask dataframes.  This filter is intended
    to limit the amount of data read into memory for the standard analysis.

    Parameters
    ----------
    df_coords: pd.DataFrame
    df_signal: pd.DataFrame
    df_segment_join: pd.DataFrame

    Returns
    -------
    df: dask.DataFrame or pd.DataFrame
    """
    df = df_coords.join(df_segment_join.astype({"segment_id": "Int32"}))
    df = df[df["segment_id"].isnull()]
    df.drop(columns="segment_id", inplace=True)
    return pd.merge(
        df,
        df_signal,
        left_on=["feature", "channel_detected"],
        right_on=["feature", "channel"],
    )


def calculate_carry_over_correction(df, min_quantile, max_quantile):
    """Analyze amount of signal present in later rounds for a detected dot.

    Analyzes is filtered for same-channel analysis with autofluoresence removed.  Quantiles
    of the detected signal (per-image) are calculated, and carry-over signal is normalized to
    the detected signal.

    This analysis assumes dots are well isolated to avoid contamination.

    Parameters
    ----------
    df: pd.DataFrame
    min_quantile: float
    max_quantile: float

    Returns
    -------
    df_filtered: pd.DataFrame
        index: feature
        columns: round_detected, channel_detected, segment_id, signal, round, channel,
                 signal_norm, quantile
    df_stats: pd.DataFrame
        Carry over from round_detected to round.
        index: round_detected, channel_detected, round, channel
        columns: num, median, mad
    df_stats_chan: pd.DataFrame
        Carry over from round to round_detected+round_delta, averaged over all rounds.
        index: channel_detected, channel, round_delta
        columns: num, median, mad
    """
    df = filter_data(df)
    df_stats, df_stats_chan = calc_stats(df, min_quantile, max_quantile)
    return df, df_stats, df_stats_chan


def isin_filter(df, cols, vals):
    sel = True
    for col in cols:
        sel &= df[col].isin(vals)
    return df[sel]


def normalize(df, cols, values):
    valmap = dict(zip(values, range(len(values))))
    for col in cols:
        df.loc[:, col] = df[col].map(valmap)


def denormalize(df, cols, values):
    valmap = dict(zip(range(len(values)), values))
    for col in cols:
        df.loc[:, col] = df[col].map(valmap)


def apply_carry_over_correction(
    df_signal, df_stats, df_stats_chan, max_delta, min_frac
):
    """Calculates the true signal, given the observed signal and the carry-over statistics."""
    df_signal = df_signal.reset_index()
    df_stats.reset_index(inplace=True)
    df_stats_chan.reset_index(inplace=True)

    rounds = sorted(df_signal["round"].unique())
    nrounds = len(rounds)
    if rounds[-1] - rounds[0] + 1 != nrounds:
        raise ValueError("Cannot have non-continguous rounds: %s" % rounds)

    channels = sorted(df_signal["channel"].unique())
    nchannels = len(channels)

    df_stats = isin_filter(df_stats, ["round", "round_detected"], rounds)
    df_stats = isin_filter(df_stats, ["channel", "channel_detected"], channels)
    df_stats = df_stats.copy()  # Avoids warnings about setting on a view

    df_stats_chan = isin_filter(
        df_stats_chan, ["channel", "channel_detected"], channels
    )
    df_stats_chan = df_stats_chan.copy()  # Avoids warnings about setting on a view

    normalize(df_signal, ["round"], rounds)
    normalize(df_signal, ["channel"], channels)

    normalize(df_stats, ["round", "round_detected"], rounds)
    normalize(df_stats, ["channel", "channel_detected"], channels)
    normalize(df_stats_chan, ["channel", "channel_detected"], channels)

    matrix = correction_matrix(
        df_stats, df_stats_chan, nrounds, nchannels, max_delta, min_frac
    )

    nkinds = len(df_signal["kind"].unique())
    nsegments = len(df_signal["segment"].unique())

    df_signal.set_index(["kind", "channel", "round", "segment"], inplace=True)
    df_sum = df_signal["sum"]

    shape = (nkinds, nchannels, nrounds, nsegments)
    signal = np.zeros(shape, df_sum.dtype)
    indexer = tuple(df_sum.index.codes)
    signal[indexer] = df_sum.values

    signal_corr = np.linalg.solve(matrix, signal).astype(df_sum.dtype)

    df_result = pd.Series(
        signal_corr[indexer], index=df_sum.index, name="sum_corrected"
    )
    df_result = df_result.reset_index()

    denormalize(df_result, ["round"], rounds)
    denormalize(df_result, ["channel"], channels)

    df_result.set_index(["kind", "round", "channel", "segment"], inplace=True)
    df_result.sort_index(inplace=True)
    return matrix, df_result["sum_corrected"]


def correction_matrix(
    df_full, df_chan, nrounds, nchannels, max_round_delta, min_frac=0
):
    df_full = df_full[df_full["channel"] == df_full["channel_detected"]]
    df_full = df_full[(df_full["round"] - df_full["round_detected"]) <= max_round_delta]

    df_chan = df_chan[df_chan["channel"] == df_chan["channel_detected"]]
    df_chan = df_chan[df_chan["round_delta"] <= max_round_delta]

    # Base matrix is the identity in every channel.
    matrix = np.zeros((nchannels, nrounds, nrounds))
    matrix[:] = np.identity(nrounds)

    # Start with a baseline of the average across rounds.
    df_chan = df_chan.set_index(["channel", "round_delta"])
    for (chn, delta), value in df_chan["median"].iteritems():
        for rnd in range(nrounds - delta):
            matrix[chn, rnd + delta, rnd] = value

    # Add specific measurements when available.
    df_full = df_full.set_index(["channel", "round", "round_detected"])
    index_full_values = np.array(df_full.index.values.tolist())
    indexer_full = tuple(index_full_values.T)
    matrix[indexer_full] = df_full["median"].values

    matrix[matrix < min_frac] = 0
    return matrix


def filter_data(df_full):
    """Removes autofluoresence and calculate signal quantile."""
    logger.warning("calculate_carry_over_correction::filter_data")
    # Add detected signal and normalize.
    df_detect = df_full[df_full["round"] == df_full["round_detected"]]
    logger.warning("calculate_carry_over_correction 1")
    df_full["signal_detected"] = df_detect["signal"]
    logger.warning("calculate_carry_over_correction 2")
    df_full["signal_norm"] = df_full["signal"] / df_full["signal_detected"]
    logger.warning("calculate_carry_over_correction 3")
    df_full.drop(columns="signal_detected", inplace=True)

    # Remove auto-fluoresence
    df_filtered = filter_autofluoresence(df_full)
    logger.warning("calculate_carry_over_correction 4")
    logger.debug("Number of filtered dots: %d", len(df_filtered.index.unique()))

    # Add quantile for later analysis.
    df_detect = df_filtered[df_filtered["round"] == df_filtered["round_detected"]]
    logger.warning("calculate_carry_over_correction 5")
    grouped = df_detect.groupby(["round_detected", "channel_detected"])
    logger.warning("calculate_carry_over_correction 6")
    df_filtered["quantile"] = grouped["signal"].rank(pct=True)
    logger.warning("calculate_carry_over_correction 7")

    return df_filtered


def filter_autofluoresence(df_norm):
    # The following groupby/filter is 10x slower than the specialized implementation below,
    # which is faster due to using numpy arrays (.values) and only using the single column
    # neccesary (signal_norm).
    # filter_autofluoresence = lambda df: np.count_nonzero(df['signal_norm'] > 0.5) == 1
    # df_filtered_auto = df_norm.groupby('feature').filter(filter_autofluoresence)
    logger.warning("filter_autofluoresence 1")
    calc_autofluoresence = lambda s: np.count_nonzero(s.values > 0.5)
    high_signal = df_norm["signal_norm"].groupby("feature").apply(calc_autofluoresence)
    logger.warning("filter_autofluoresence 2")
    keep_features = high_signal[high_signal == 1].index.unique()
    logger.warning("filter_autofluoresence 3")
    result = df_norm.loc[keep_features]
    logger.warning("filter_autofluoresence 4")
    return result


def calc_stats(df_data, min_quantile, max_quantile):
    logger.warning("calculate_carry_over_correction::calc_stats")
    # Copy to avoid problems with adding column to view later on...
    df_ana = df_data[
        (df_data["quantile"] >= min_quantile)
        & (df_data["quantile"] <= max_quantile)
        & (df_data["round"] > df_data["round_detected"])
    ].copy()
    logger.warning("calculate_carry_over_correction copy done")

    # TODO: This catches when no data is present.  Catch any combination of round/channel with no features.
    if len(df_ana.index) == 0:
        raise CarryOverError("Carry-over found no features")

    # Do stats using median to avoid outlier problems.
    # TODO: Use to Poisson stats
    def agg_func(frame):
        data = frame["signal_norm"]
        num = len(data)
        median = np.median(data)
        mad = scipy.stats.median_abs_deviation(data, scale="normal")
        return pd.Series({"num": num, "median": median, "mad": mad})

    grouped = df_ana.groupby(["round_detected", "channel_detected", "round", "channel"])
    logger.warning("calculate_carry_over_correction groupby 1")
    df_stats = grouped[["signal_norm"]].apply(agg_func)
    logger.warning("calculate_carry_over_correction apply")
    df_stats = df_stats.astype({"num": np.int64})
    logger.warning("calculate_carry_over_correction astype 1")

    df_ana["round_delta"] = df_ana["round"] - df_ana["round_detected"]
    logger.warning("calculate_carry_over_correction round_delta")
    df_stats_chan = df_ana.groupby(["channel_detected", "channel", "round_delta"])[
        ["signal_norm"]
    ].apply(agg_func)
    logger.warning("calculate_carry_over_correction apply 2")
    df_stats_chan = df_stats_chan.astype({"num": np.int64})
    logger.warning("calculate_carry_over_correction astype 2")

    return df_stats, df_stats_chan
