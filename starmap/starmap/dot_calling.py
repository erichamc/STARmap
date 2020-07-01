"""Module for calling dots using an analysis dataframe."""

import pandas as pd


def call(df_analysis, barcode_to_gene, pct=False):
    """Add columns to dataframe with called channels and genes for dots.

    Args:
      df_analysis: Dataframe with R{round}_C{channel}_signal columns for each round x channel.
      barcode_to_gene: dictionary from channel barcode (e.g. '045123') to gene name.
      pct: If true, do percentile normalization on a signal column before using it.
    """
    suffix = ''

    if pct:
        cols_signal = []
        cols_pct = []
        for rnd in range(6):
            for chn in range(4):
                cols_signal.append(f'R{rnd}_C{chn}_signal')
                cols_pct.append(f'R{rnd}_C{chn}_signal_pct')
        df_analysis[cols_pct] = df_analysis[cols_signal].rank(pct=True)
        suffix = '_pct'

    def round_max(row):
        """Calculate the channel with maximum signal for each round, and lookup the corresponding barcode."""
        chns = []
        for rnd in range(6):
            max_chn = max_val = None
            for chn in range(4):
                val = row[f'R{rnd}_C{chn}_signal{suffix}']
                if max_chn is None or val > max_val:
                    max_chn, max_val = chn, val
            chns.append(max_chn)
        barcode = ''.join(str(c) for c in chns)
        gene = barcode_to_gene.get(barcode, 'NA')
        return pd.Series([barcode, gene])

    df_analysis[['chns', 'gene']] = df_analysis.apply(round_max, axis=1)
    return df_analysis


def create_annotations(df_analysis, annotations_limit=50):
    """Create annotations for the viewer from a sampling of dots with invalid and valid barcodes."""
    valid = df_analysis.gene != 'NA'
    annotations = {}
    for name, color in [('valid', '#FFB6C1'), ('invalid', '#FFFFFF')]:
        if name == 'valid':
            df_layer = df_analysis[valid]
        else:
            df_layer = df_analysis[~valid]
        df_layer = df_layer.sample(annotations_limit)
        points = {str(i): (row.z, row.y, row.x) for i, row in enumerate(df_layer.itertuples())}
        annotations[name] = {'color': color, 'points': points}
    return annotations
