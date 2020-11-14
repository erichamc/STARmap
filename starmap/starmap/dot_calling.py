"""Module for calling dots using an analysis dataframe."""

import dask
import numpy as np
import pandas as pd

from starmap import io


def call_genes(df_signal, barcode_map, algorithm='max', min_confidence_level=5):
    """Call genes for each feature in df.

    Parameters
    ----------
    df_signal: pd.DataFrame
        Dataframe is indexed by ('feature', 'round', 'channel')
        Feature signal is in column 'signal'
    barcode_map: dct of str->str
        Map from channel barcode (e.g. '021232') to gene name
    algorithm: str
        Algorithm to use to create barcode.  Either:
            max: max signal across channels is used
            pct: max percintile, after independently normalizing each ('round', 'channel')
    min_confidence_level: float
        Base calls below this level are counted as bad and the # bad channels is reported

    Returns
    -------
    df_calls: pd.DataFrame
        Dataframe indexed by 'feature'
        Columns are
            barcode: str indicating channels were called for each round, e.g. '021232'
            confidence: list of floats of size num_channels
            nbad: int precomputed number of bad channels for given confidence
            gene: str name of gene (None if not in barcode map)
    """
    if algorithm == 'max':
        column = 'signal'
    elif algorithm == 'pct':
        df_signal['signal_pct'] = df_signal.groupby(['round', 'channel'])['signal'].rank(pct=True)
        column = 'signal_pct'
    else:
        raise ValueError('Unknown dot calling algorithm: %s' % algorithm)

    # Calls best base per round
    df_calls = df_signal.groupby(level=['feature', 'round'], sort=False).apply(call_round, column=column)
    df_calls = df_calls.astype({'channel': np.uint8})

    # Creates barcode and lookup gene.
    df_calls = df_calls.groupby(level='feature', sort=False).apply(make_barcode,
                                                                   min_confidence_level=min_confidence_level)
    df_calls['gene'] = df_calls['barcode'].map(barcode_map)
    return df_calls


def call_round(df, column='signal'):
    """Calls the channel with highest signal and returns a confidence score.  Returns pd.Series for use in apply.


    chastity = (max - lowest) / ((max - lowest) + (second - lowest))
    confidence = -10 * log10(1 - chastity)
    """
    signal = df[column].to_numpy()
    max_idx = sort_and_max_idx_4(signal)
    channel = df.index[max_idx][2]  # index is (feature, round, channel)

    signal -= signal[-1]
    chastity = signal[0] / (signal[0] + signal[1])

    confidence = -10 * np.log10(1 - chastity)
    return pd.Series({'channel': channel, 'confidence': confidence})


def make_barcode(df, min_confidence_level=5):
    """Assembles barcode, confidences, and #bad calls for a single feature."""
    barcode = ''.join(map(str, df['channel']))
    confidence = df['confidence'].to_numpy()
    nbad = np.count_nonzero(confidence < min_confidence_level)
    return pd.Series({'barcode': barcode, 'confidence': confidence, 'nbad': nbad})


def write_all_annotations(df_calls, df_coords, path, resolution=None, shape=None):
    """For each gene, writes neuroglancer point annotation set with locations."""
    df_full = df_calls.join(df_coords)
    pathmap = {}
    tasks = []
    for gene, df_gene in df_full.groupby('gene'):
        dirname_gene = io.join(path, gene)
        pathmap[gene] = dirname_gene
        task = dask.delayed(write_point_annotations)(df_gene, dirname_gene, resolution, shape)
        tasks.append(task)
    return pathmap, tasks


def write_point_annotations(frame, dirname, resolution=None, shape=None):
    """Writes a single neuroglancer point annotation set."""
    ids = frame.index.to_list()
    coords_xyz = frame[['x', 'y', 'z']].to_numpy()

    if resolution is not None:
        resolution_xyz = resolution[::-1]
    else:
        resolution_xyz = frame.attrs['resolution'][::-1]

    if shape is not None:
        shape_xyz = shape[::-1]
    else:
        shape_xyz = frame.attrs['shape'][::-1]

    from starmap import annotations
    annotations.write_point_annotations(ids, coords_xyz, resolution_xyz, shape_xyz, dirname)


def sort_and_max_idx_4(values):
    """Sort network for size-4 list.  Faster than using typical sorting.

    Speeds up round calling by 2x.
    """
    indices = np.array([0, 1, 2, 3])
    if values[0] < values[1]:
        values[[0, 1]] = values[[1, 0]]
        indices[[0, 1]] = indices[[1, 0]]
    if values[2] < values[3]:
        values[[2, 3]] = values[[3, 2]]
        indices[[2, 3]] = indices[[3, 2]]
    if values[0] < values[2]:
        values[[0, 2]] = values[[2, 0]]
        indices[[0, 2]] = indices[[2, 0]]
    if values[1] < values[3]:
        values[[1, 3]] = values[[3, 1]]
    if values[1] < values[2]:
        values[[1, 2]] = values[[2, 1]]
    return indices[0]
