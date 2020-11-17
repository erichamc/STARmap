"""Module for calling dots using an analysis dataframe."""

import dask
import dask.dataframe as dd
from dask.dataframe.utils import make_meta
import numpy as np
import pandas as pd

from starmap import io


def call_genes(df_signal, barcode_map, confidence_threshold):
    """Call genes for each feature in df.

    Parameters
    ----------
    df_signal: pd.DataFrame
        Dataframe is indexed by ('feature', 'round', 'channel')
        Feature signal is in column 'signal'
    barcode_map: dct of str->str
        Map from channel barcode (e.g. '021232') to gene name
    confidence_threshold: float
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
    # TODO: It may be faster to do the barcode_map as a final .map() call, rather than pass it
    # into every apply call.  Needs benchmarking.

    # Use kwargs to optionally specify meta when using dask.
    kwargs = dict(confidence_threshold=confidence_threshold, barcode_map=barcode_map)
    if isinstance(df_signal, dd.DataFrame):
        kwargs['meta'] = make_meta([('barcode', str), ('confidence', object), ('nbad', np.int8), ('gene', str)],
                                   index=pd.Index([0], name='feature'))

    return df_signal.groupby('feature').apply(call_gene, **kwargs)


def call_gene(df, confidence_threshold, barcode_map, meta=None):
    round_calls = [call_round(d) for _, d in df.groupby('round')]  # groupby automatically sorts by round
    barcode = ''.join(str(c[0]) for c in round_calls)
    gene = barcode_map.get(barcode)
    confidence = np.array([c[1] for c in round_calls])
    num_bad = np.count_nonzero(confidence < confidence_threshold)
    return pd.Series({'barcode': barcode, 'confidence': confidence, 'nbad': num_bad, 'gene': gene})


def call_round(df):
    """Calls the channel with highest signal and returns a confidence score.  Returns pd.Series for use in apply.

    chastity = (max - lowest) / ((max - lowest) + (second - lowest))
    confidence = -10 * log10(1 - chastity)
    """
    signal = df['signal'].to_numpy()
    # NOTE: The following in-place sort reorders the signal column of df without reordering the index
    max_idx = sort_and_max_idx_4(signal)
    channel = df['channel'].iloc[max_idx]

    signal -= signal[-1]
    chastity = signal[0] / (signal[0] + signal[1])

    confidence = -10 * np.log10(1 - chastity)
    return channel, confidence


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
