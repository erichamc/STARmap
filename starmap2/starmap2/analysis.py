"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy.ndimage import measurements


def stats(image, labels):
    """Calculate count, sum, and center-of-mass for each non-zero label.

    Parameters
    ----------
    image : n-d array
        Data from which to extract statistics about sums and centers of mass
    labels : n-d array of integers with same shape as `image`
        Statistics are calculated for a set of pixels with the same non-zero label

    Returns
    -------
    dataframe : dask dataframe
        Each row consists of the statistics for one label.
        Index is `label`
        Columns are `count`, `sum` and `com_n` for n in range(image.ndim)
    """
    image_chunks = da.asarray(image).to_delayed().ravel()
    labels_chunks = da.asarray(labels).to_delayed().ravel()

    results = []
    for image_chunk, labels_chunk in zip(image_chunks, labels_chunks):
        offsets = np.array(image_chunk.key[1:]) * np.array(image.chunksize)
        result = dask.delayed(stats_chunk)(image_chunk, labels_chunk, offsets)
        results.append(result)

    dask_df = dd.from_delayed(results).groupby('label').sum()

    # Need to normalize to get actual center-of-mass columns.  The center-of-mass columns
    # returned be `stats_chunk` are weighted so that they can be combined across chunks
    # if a label appears in multiple chunks.
    com_cols = [col for col in dask_df.columns if col.startswith('com_')]
    for com_col in com_cols:
        dask_df[com_col] /= dask_df['sum']
    return dask_df


def stats_chunk(image_chunk, labels_chunk, offsets):
    index = np.unique(labels_chunk)
    if index[0] == 0:
        index = index[1:]

    count, total = measurements._stats(image_chunk, labels_chunk, index)
    com = measurements.center_of_mass(image_chunk, labels_chunk, index)
    if com:
        com = np.asarray(com)
    else:
        com = np.zeros((0, image_chunk.ndim))
    com += offsets
    com = com.T * total

    data = {'label': index, 'count': count, 'sum': total}

    for dim in range(image_chunk.ndim):
        data[f'com_{dim}'] = com[dim]

    return pd.DataFrame(data)
