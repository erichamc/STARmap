"""Analysis methods for calculating amount of signal that carries over round-to-round."""
import logging

import numpy as np
import pandas as pd
import scipy.stats
import xarray as xr

logger = logging.getLogger(__name__)


def calculate_carry_over_correction(
    df_coords, df_signal, df_segment_join, min_quantile, max_quantile
):
    """Analyze amount of signal present in later rounds for a detected dot.

    Analyzes is filtered for same-channel analysis with autofluoresence removed.  Quantiles
    of the detected signal (per-image) are calculated, and carry-over signal is normalized to
    the detected signal.

    Indices of returned dataframes have the capacity to handle cross-channel carry-over, but
    that is not implemented (channel_detected always equals channel).

    This analysis assumes dots are well isolated to avoid contamination.

    Parameters
    ----------
    df_coords: pd.DataFrame
    df_signal: pd.DataFrame
    df_segment_join: pd.DataFrame
    min_quantile: float
    max_quantile: float

    Returns
    -------
    df_filtered: pd.DataFrame
        index: feature
        columns: round_detected, channel_detected, segment_id, signal, round, channel,
                 signal_detected, signal_norm, quantile
    df_stats: pd.DataFrame
        Carry over from round_detected to round.
        index: round_detected, channel_detected, round, channel
        columns: num, median, mad
    df_stats_chan: pd.DataFrame
        Carry over from round to round_detected+round_delta, averaged over all rounds.
        index: channel_detected, channel, round_delta
        columns: num, median, mad
    """
    df_filtered = filter_data(df_coords, df_signal, df_segment_join)
    df_stats, df_stats_chan = calc_stats(df_filtered, min_quantile, max_quantile)
    return df_filtered, df_stats, df_stats_chan


def apply_carry_over_correction(
    df_signal, df_stats, df_stats_chan, max_delta, min_frac
):
    """Calculates the true signal, given the observed signal and the carry-over statistics."""
    rounds = sorted(df_signal["round"].unique())
    channels = sorted(df_signal["channel"].unique())

    matrix = correction_matrix(
        df_stats, df_stats_chan, rounds, channels, max_delta, min_frac
    )

    kinds = []
    result = []
    for kind, df in df_signal.groupby("kind"):
        kinds.append(kind)
        df = df.reset_index().set_index(["channel", "round", "segment"])
        signal = xr.DataArray.from_series(df["sum"])
        signal_corr = solve(signal, matrix)
        df_signal_corr = signal_corr.T.to_series()
        result.append(df_signal_corr)
    df_result = pd.concat(result, keys=kinds, names=["kind"])
    return matrix, df_result


def solve(signal, matrix):
    assert signal.dims == ("channel", "round", "segment")
    assert matrix.dims == ("channel", "round", "round_detect")

    matrix = matrix.sel(channel=signal["channel"].values)
    matrix = matrix.sel(round=signal["round"].values)
    matrix = matrix.sel(round_detect=signal["round"].values)

    assert (signal["round"].values == matrix["round"].values).all()
    assert (signal["channel"].values == matrix["channel"].values).all()
    assert (signal["round"].values == matrix["round_detect"].values).all()

    signal_true = np.linalg.solve(matrix, signal)

    return xr.DataArray(
        signal_true,
        dims=signal.dims,
        coords=signal.coords,
        attrs=signal.attrs,
        name=signal.name,
    )


def correction_matrix(
    df_stats, df_stats_chan, rounds, channels, max_round_delta, min_frac=0
):
    df_median = df_stats[["num", "median", "mad"]]
    df_median_chan = df_stats_chan[["median", "mad"]]

    nrounds = len(rounds)

    matrix = xr.DataArray(
        0.0, coords=[("channel", channels), ("round", rounds), ("round_detect", rounds)]
    )
    matrix[:] = np.identity(len(rounds))

    for chn in channels:
        for rnd_detect_idx in range(nrounds):
            rnd_detect = rounds[rnd_detect_idx]
            rnd_max = min(nrounds, rnd_detect_idx + max_round_delta + 1)
            for rnd_idx in range(rnd_detect_idx + 1, rnd_max):
                rnd = rounds[rnd_idx]
                mat_loc = (chn, rnd, rnd_detect)
                df_loc = (rnd_detect, chn, rnd, chn)
                if df_loc in df_median.index:
                    matrix.loc[mat_loc] = df_median.loc[df_loc]["median"]
                else:  # If missing, fall back to average across rounds.
                    df_chan_loc = (chn, chn, rnd - rnd_detect)
                    if df_chan_loc in df_median_chan.index:
                        matrix.loc[mat_loc] = df_median_chan.loc[df_chan_loc]["median"]
    # Multi-dimensional boolean indexing is not supported in xarray, so use xr.where
    # matrix[matrix < min_frac] = 0
    return xr.where(matrix < min_frac, 0, matrix)


def filter_data(df_coords, df_signal, df_segment_join):
    """Selects relevant data for carry-over analysis and removes autofluoresence."""
    logger.debug("Total number of sparse features: %d", len(df_coords.index))

    df_coords = df_coords.join(df_segment_join.astype({"segment_id": "Int64"}))
    df_coords = df_coords[df_coords["segment_id"].isnull()]
    logger.debug("Number of selected dots: %d", len(df_coords.index))

    df_full = df_coords.join(df_signal)
    df_full = df_full[df_full["channel_detected"] == df_full["channel"]]

    # Add detected signal and normalize.
    df_detect = df_full[df_full["round"] == df_full["round_detected"]]
    df_full["signal_detected"] = df_detect["signal"]
    df_full["signal_norm"] = df_full["signal"] / df_full["signal_detected"]

    # Remove auto-fluoresence
    df_filtered = filter_autofluoresence(df_full)
    logger.debug("Number of filtered dots: %d", len(df_filtered.index.unique()))

    # Add quantile for later analysis.
    df_detect = df_filtered[df_filtered["round"] == df_filtered["round_detected"]]
    grouped = df_detect.groupby(["round_detected", "channel_detected"])
    df_filtered["quantile"] = grouped["signal"].rank(pct=True)

    return df_filtered


def filter_autofluoresence(df_norm):
    # The following groupby/filter is 10x slower than the specialized implementation below,
    # which is faster due to using numpy arrays (.values) and only using the single column
    # neccesary (signal_norm).
    # filter_autofluoresence = lambda df: np.count_nonzero(df['signal_norm'] > 0.5) == 1
    # df_filtered_auto = df_norm.groupby('feature').filter(filter_autofluoresence)
    calc_autofluoresence = lambda s: np.count_nonzero(s.values > 0.5)
    high_signal = df_norm["signal_norm"].groupby("feature").apply(calc_autofluoresence)
    keep_features = high_signal[high_signal == 1].index.unique()
    return df_norm.loc[keep_features]


def calc_stats(df_data, min_quantile, max_quantile):
    df_ana = df_data[
        (df_data["quantile"] >= min_quantile)
        & (df_data["quantile"] <= max_quantile)
        & (df_data["round"] > df_data["round_detected"])
    ]
    df_ana = (
        df_ana.copy()
    )  # Copy to avoid problems with adding column to view later on...

    # Do stats using median to avoid outlier problems.
    # TODO: Use to Poisson stats
    def agg_func(frame):
        data = frame["signal_norm"]
        num = len(data)
        median = np.median(data)
        mad = scipy.stats.median_abs_deviation(data, scale="normal")
        return pd.Series({"num": num, "median": median, "mad": mad})

    grouped = df_ana.groupby(["round_detected", "channel_detected", "round", "channel"])
    df_stats = grouped[["signal_norm"]].apply(agg_func)
    df_stats = df_stats.astype({"num": np.int64})

    df_ana["round_delta"] = df_ana["round"] - df_ana["round_detected"]
    df_stats_chan = df_ana.groupby(["channel_detected", "channel", "round_delta"])[
        ["signal_norm"]
    ].apply(agg_func)
    df_stats_chan = df_stats_chan.astype({"num": np.int64})

    return df_stats, df_stats_chan
