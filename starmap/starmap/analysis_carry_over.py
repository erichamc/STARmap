"""Analysis methods for calculating amount of signal that carries over round-to-round."""
import logging

import numpy as np
import pandas as pd
import scipy.stats
import xarray as xr

logger = logging.getLogger(__name__)


def analyze(df_coords, df_signal, df_segment_join, rounds, channels, min_quantile, max_quantile):
    df_filtered = filter_data(df_coords, df_signal, df_segment_join, rounds, channels)
    df_stats, df_stats_chan = calc_stats(df_filtered, min_quantile, max_quantile)
    return df_filtered, df_stats, df_stats_chan


def correct(df_signal, df_stats, df_stats_chan, max_delta):
    nrounds, nchannels = df_signal[['round', 'channel']].nunique()
    df_signal = df_signal.reset_index().set_index(['channel', 'round', 'feature'])
    matrix = correction_matrix(df_stats, df_stats_chan, nrounds, nchannels, max_delta)
    xr.DataArray.from_series(df_signal['signal'])
    return df_signal


def correction_matrix(df_stats, df_stats_chan, nrounds, nchannels, max_delta):
    matrix = np.empty((nchannels, nrounds, nrounds))
    matrix[:] = np.identity(nrounds)

    for chn in range(nchannels):
        for rnd in range(nrounds):
            rnd2_max = min(nrounds, rnd + max_delta + 1)
            for rnd2 in range(rnd + 1, rnd2_max):
                df_loc = (rnd, chn, rnd2, chn)
                if df_loc in df_stats.index:
                    mat_loc = (chn, rnd, rnd2)
                    matrix[mat_loc] = df_stats.loc[df_loc]
                else:
                    df_chan_loc = (chn, chn)
                    if df_chan_loc in df_stats_chan.index:
                        mat_loc_chan = (chn, chn)
                        matrix[mat_loc_chan] = df_stats_chan.loc[df_chan_loc]
    return matrix


def filter_data(df_coords, df_signal, df_segment_join, rounds, channels):
    """Selects relevant data for carry-over analysis and removes autofluoresence."""
    logger.debug('Total number of sparse features: %d', len(df_coords.index))

    df_coords = df_coords.join(df_segment_join.astype({'segment_id': 'Int64'}))
    df_coords = df_coords[df_coords['segment_id'].isnull()]
    df_coords = df_coords[df_coords['round_detected'].isin(rounds) & df_coords['channel_detected'].isin(channels)]
    logger.debug('Number of selected dots: %d', len(df_coords.index))

    df_signal = df_signal[df_signal['round'].isin(rounds) & df_signal['channel'].isin(channels)]

    df_full = df_coords.join(df_signal)
    df_full = df_full[df_full['channel_detected'] == df_full['channel']]

    # Add detected signal and normalize.
    df_detect = df_full[df_full['round'] == df_full['round_detected']]
    df_full['signal_detected'] = df_detect['signal']
    df_full['signal_norm'] = df_full['signal'] / df_full['signal_detected']

    # Remove auto-fluoresence
    df_filtered = filter_autofluoresence(df_full)
    logger.debug('Number of filtered dots: %d', len(df_filtered.index.unique()))

    # Add quantile for later analysis.
    df_detect = df_filtered[df_filtered['round'] == df_filtered['round_detected']]
    grouped = df_detect.groupby(['round_detected', 'channel_detected'])
    df_filtered['quantile'] = grouped['signal'].rank(pct=True)

    return df_filtered


def filter_autofluoresence(df_norm):
    # The following groupby/filter is 10x slower than the specialized implementation below,
    # which is faster due to using numpy arrays (.values) and only using the single column
    # neccesary (signal_norm).
    # filter_autofluoresence = lambda df: np.count_nonzero(df['signal_norm'] > 0.5) == 1
    # df_filtered_auto = df_norm.groupby('feature').filter(filter_autofluoresence)
    calc_autofluoresence = lambda s: np.count_nonzero(s.values > 0.5)
    high_signal = df_norm['signal_norm'].groupby('feature').apply(calc_autofluoresence)
    keep_features = high_signal[high_signal == 1].index.unique()
    return df_norm.loc[keep_features]


def calc_stats(df_data, min_quantile, max_quantile):
    df_ana = df_data[(df_data['quantile'] >= min_quantile) & (df_data['quantile'] <= max_quantile) &
                     (df_data['round'] > df_data['round_detected'])]

    # Do stats using median to avoid outlier problems.
    # TODO: Use to Poisson stats
    def agg_func(df):
        data = df['signal_norm']
        num = len(data)
        median = np.median(data)
        mad = scipy.stats.median_abs_deviation(data, scale='normal')
        return pd.Series({'num': num, 'median': median, 'mad': mad})

    df_stats = df_ana.groupby(['round_detected', 'channel_detected', 'round', 'channel'])[['signal_norm']].apply(agg_func)
    df_stats = df_stats.astype({'num': np.int})

    df_ana_chan = df_ana[df_ana['round'] == df_ana['round_detected'] + 1]
    df_stats_chan = df_ana_chan.groupby(['channel_detected', 'channel'])[['signal_norm']].apply(agg_func)
    df_stats_chan = df_stats_chan.astype({'num': np.int})

    return df_stats, df_stats_chan
