"""Module for calling dots using an analysis dataframe."""

import dask

from starmap import io


def call(df_signal, barcode_map, algorithm):
    if algorithm == 'max':
        return call_by_max(df_signal, barcode_map)
    if algorithm == 'pct':
        return call_by_pct(df_signal, barcode_map)
    raise ValueError('Unknown dot calling algorithm: %s' % algorithm)


def call_by_max(df_signal, barcode_map):
    df_signal = df_signal.reset_index()
    df_idxmax = df_signal.groupby(['feature', 'round'])['signal'].idxmax()
    df_maxes = df_signal.loc[df_idxmax]
    return call_barcode(df_maxes, barcode_map)


def call_by_pct(df_signal, barcode_map):
    df_signal['signal_pct'] = df_signal.groupby(['round', 'channel'])['signal'].rank(pct=True)

    df_reset = df_signal.reset_index()
    df_maxes = df_reset.groupby(['feature', 'round'])['signal_pct'].idxmax()
    df_maxes = df_reset.loc[df_maxes]

    return call_barcode(df_maxes, barcode_map)


def call_barcode(df_maxes, barcode_map):
    def mkbarcode(x):
        x = x.sort_values(['round'])
        chns = [str(v) for v in x['channel']]
        return ''.join(chns)

    df_calls = df_maxes.groupby(['feature']).apply(mkbarcode).to_frame(name='barcode')
    df_calls['gene'] = df_calls['barcode'].map(barcode_map)
    return df_calls


def write_all_annotations(df_calls, df_coords, path, resolution=None, shape=None):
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
