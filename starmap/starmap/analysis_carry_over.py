import numpy as np
import pandas as pd


def analyze(df_joined, min_quantile, max_quantile, nquantiles=100, nlargest=10):
    """"""
    df_detect = df_joined[df_joined['round'] == df_joined['round_detected']]

    df_joined['signal_norm'] = df_joined['signal'] / df_detect['signal']

    filter_autofluoresence = lambda df: np.count_nonzero(df['signal_norm'] > 0.5) == 1
    df_filtered_auto = df_joined.groupby('feature').filter(filter_autofluoresence)

    df_dots_grouped = df_filtered_auto.loc[df_detect.index].groupby(['round', 'channel'])['signal']

    df_dots_stats = df_dots_grouped.agg(['size', 'median'])

    df_dots_largest_idx = df_dots_grouped.nlargest(nlargest).index
    df_dots_largest = df_filtered_auto.loc[df_dots_largest_idx]

    deciles = lambda x: pd.qcut(x, nquantiles, labels=False, duplicates='drop')
    df_filtered_auto['signal_quantile'] = df_filtered_auto.groupby(['round', 'channel'])['signal'].transform(deciles)
    df_filtered_auto['round_offset'] = df_filtered_auto['round'] - df_filtered_auto['round_detected']

    df_carry_over = df_filtered_auto[(df_filtered_auto['round_offset'] == 1)
                                     & (df_filtered_auto['signal_quantile'] >= min_quantile) &
                                     (df_filtered_auto['signal_quantile'] < max_quantile)]
    df_carry_over = df_carry_over.groupby(['round', 'channel'])['signal_norm'].agg(['mean', 'std'])

    df_stats = df_carry_over.join(df_dots_stats)

    return df_stats, df_dots_largest
