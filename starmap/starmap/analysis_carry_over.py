"""Analysis methods for calculating amount of signal that carries over round-to-round."""

import numpy as np
import pandas as pd


def add_encodings(df_data, encoding_data):
    rnds, chns, encodings = encoding_data
    rnd_chn = zip(rnds, chns)
    encoding_map = {k: v for k, v in zip(rnd_chn, encodings)}

    def add_encoding(rnd_name, chn_name, enc_name):
        df_data[enc_name] = list(zip(df_data[rnd_name], df_data[chn_name]))
        df_data[enc_name] = df_data[enc_name].map(encoding_map)

    add_encoding('round', 'channel', 'encoding')
    add_encoding('round_detected', 'channel_detected', 'encoding_detected')
    return df_data


def analyze(df_data, min_quantile, max_quantile, nquantiles=100, nlargest=10):
    """Calculates statistics about the carry-over signal from one round to subequent rounds."""

    # Only use dots not found in cells
    df_data = df_data[df_data['segment_id'].isnull()]

    df_detect = df_data[df_data['round'] == df_data['round_detected']]

    # Use assign to avoid adding a column to a view.
    df_data = df_data.assign(signal_norm=df_data['signal'] / df_detect['signal'])

    # The following groupby/filter is 10x slower than the specialized implementation below,
    # which is faster due to using numpy arrays (.values) and only using the single column
    # neccesary (signal_norm).
    # filter_autofluoresence = lambda df: np.count_nonzero(df['signal_norm'] > 0.5) == 1
    # df_filtered_auto = df_joined.groupby('feature').filter(filter_autofluoresence)
    calc_autofluoresence = lambda s: np.count_nonzero(s.values > 0.5)
    high_signal = df_data['signal_norm'].groupby('feature').apply(calc_autofluoresence)
    keep_features = high_signal[high_signal == 1].index.unique()
    df_filtered_auto = df_data.loc[keep_features]

    df_detect_filtered = df_filtered_auto[df_filtered_auto['round'] == df_filtered_auto['round_detected']]
    df_dots_grouped = df_detect_filtered.groupby(['round', 'channel'])['signal']

    df_dots_stats = df_dots_grouped.agg(['size', 'median'])

    dots_largest = df_dots_grouped.nlargest(nlargest).index.get_level_values('feature')
    df_dots_largest = dots_largest.to_series().to_frame()

    quantiles = lambda x: pd.qcut(x, nquantiles, labels=False, duplicates='drop')
    df_filtered_auto['signal_quantile'] = df_filtered_auto.groupby(['round', 'channel'])['signal'].transform(quantiles)
    df_filtered_auto['round_offset'] = df_filtered_auto['round'] - df_filtered_auto['round_detected']

    df_carry_over = df_filtered_auto[(df_filtered_auto['round_offset'] == 1)
                                     & (df_filtered_auto['signal_quantile'] >= min_quantile) &
                                     (df_filtered_auto['signal_quantile'] < max_quantile)]
    df_carry_over = df_carry_over.groupby(['round_detected', 'channel_detected',
                                           'round'])['signal_norm'].agg(['mean', 'std'])

    return df_dots_stats, df_carry_over, df_dots_largest


'acquisition_round',
