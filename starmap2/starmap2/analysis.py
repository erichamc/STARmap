"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy.ndimage import measurements


def analyze(data, mask_nucleus, mask_cell_body, dapi_channels, round_base=0):
    # TODO: Avoid need to lookup `registered` throughout
    data_dapi = data[round_base]['registered'].sel(round=round_base, channel=dapi_channels[round_base])

    df_nucleus = stats(data_dapi, mask_nucleus, desired_stats=['count', 'sum', 'com'])
    df_cell_body = stats(data_dapi, mask_cell_body, desired_stats=['count', 'sum'])

    # TODO: This loop can likely be done via map_blocks.
    df_stain = []
    for rnd, arr in data.items():
        arr = arr['registered']
        for channel in arr.channel.values:
            # Skip dapi channels
            if dapi_channels[rnd] == channel:
                continue
            data_chn = arr.sel(round=rnd, channel=channel)
            df_chn = stats(data_chn, mask_cell_body, desired_stats=['sum'])
            df_chn['round'] = rnd
            df_chn['channel'] = channel
            df_stain.append(df_chn)
    df_stain = dd.concat(df_stain)

    return {'nucleus': df_nucleus, 'cell_body': df_cell_body, 'stain': df_stain}


def stats(image, labels, desired_stats=None):
    """Calculate count, sum, and center-of-mass for each non-zero label.

    Parameters
    ----------
    image : n-d array
        Data from which to extract statistics about sums and centers of mass
    labels : n-d array of integers with same shape as `image`
        Statistics are calculated for a set of pixels with the same non-zero label
    desired_stats : sequence of strings:
        Statistics to calculate.  One or more of: 'count', 'sum', 'com'

    Returns
    -------
    dataframe : dask dataframe
        Each row consists of the statistics for one label.
        Index is `label`
        Columns are `count`, `sum` and `com_<n>` for n in range(image.ndim)
    """
    image = da.asarray(image)
    labels = da.asarray(labels)
    if desired_stats is None:
        desired_stats = ['count', 'sum', 'com']

    image_chunks = image.to_delayed().ravel()
    labels_chunks = labels.to_delayed().ravel()

    results = []
    for image_chunk, labels_chunk in zip(image_chunks, labels_chunks):
        offsets = np.array(image_chunk.key[1:]) * np.array(image.chunksize)
        result = dask.delayed(stats_chunk)(image_chunk, labels_chunk, desired_stats, offsets)
        results.append(result)

    dask_df = dd.from_delayed(results).groupby('label').sum()

    # Need to normalize to get actual center-of-mass columns.  The center-of-mass columns
    # returned by `stats_chunk` are weighted so that they can be combined across chunks
    # if a label appears in multiple chunks.
    for col in dask_df.columns:
        if col.startswith('com_'):
            dask_df[col] /= dask_df['sum']
    return dask_df


def stats_chunk(image_chunk, labels_chunk, desired_stats, offsets):
    index = np.unique(labels_chunk)
    if index[0] == 0:
        index = index[1:]

    data = {'label': index}

    if 'count' in desired_stats or 'sum' in desired_stats:
        count, total = measurements._stats(image_chunk, labels_chunk, index)
        if 'count' in desired_stats:
            data['count'] = count
        if 'sum' in desired_stats:
            data['sum'] = total

    if 'com' in desired_stats:
        com = measurements.center_of_mass(image_chunk, labels_chunk, index)
        if com:
            com = np.asarray(com)
        else:
            com = np.zeros((0, image_chunk.ndim))
        com += offsets
        com = com.T * total
        for dim in range(image_chunk.ndim):
            data[f'com_{dim}'] = com[dim]

    return pd.DataFrame(data)
