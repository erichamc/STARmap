"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy.ndimage import measurements
import scipy.stats


def analyze(data, mask_nucleus, mask_cell_body):
    df_nucleus = []
    df_cell_body = []

    # Unify spatial chunking
    # TODO: Have this chunking passed in as a parameter.
    desired_chunks = {'z': 64, 'y': 512, 'x': 512}
    chunks = {dim: desired_chunks[dim] for dim in desired_chunks if dim in data.dims}
    data = data.chunk(chunks)
    mask_nucleus = mask_nucleus.chunk(chunks)
    mask_cell_body = mask_cell_body.chunk(chunks)

    for rnd, channel in data.volume.values:
        data_volume = data.sel(round=rnd, channel=channel)

        # if isinstance(data_volume.coords['encoding'].data, da.Array):
        #     # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
        #     # https://github.com/pydata/xarray/issues/4205
        #     data_volume.coords['encoding'] = data_volume.coords['encoding'].compute(scheduler='synchronous')

        # stain = data_volume.coords['encoding'].item()

        df_nuc = stats(data_volume, mask_nucleus, desired_stats=['sum'], bg_subtract=True)
        df_cb = stats(data_volume, mask_cell_body, desired_stats=['sum'], bg_subtract=True)

        df_nuc['round'] = rnd
        df_nuc['channel'] = channel
        # df_nuc['encoding'] = stain

        df_cb['round'] = rnd
        df_cb['channel'] = channel
        # df_cb['encoding'] = stain

        df_nucleus.append(df_nuc)
        df_cell_body.append(df_cb)

    df_nucleus = dd.concat(df_nucleus)
    df_cell_body = dd.concat(df_cell_body)

    ones = da.ones_like(mask_nucleus, dtype=np.float)
    df_nucleus_loc = stats(ones, mask_nucleus, desired_stats=['count', 'com'], bg_subtract=False)
    df_cell_body_loc = stats(ones, mask_cell_body, desired_stats=['count'], bg_subtract=False)

    df_nucleus.name = 'signal_nucleus'
    df_cell_body.name = 'signal_cell_body'
    df_nucleus_loc.name = 'stats_nucleus'
    df_cell_body_loc.name = 'stats_cell_body'

    return df_nucleus, df_cell_body, df_nucleus_loc, df_cell_body_loc


def stats(image, labels, desired_stats, bg_subtract):
    """Calculate count, sum, and center-of-mass for each non-zero label.

    Parameters
    ----------
    image : n-d array
        Data from which to extract statistics about sums and centers of mass
    labels : n-d array of integers with same shape as `image`
        Statistics are calculated for a set of pixels with the same non-zero label
    desired_stats : sequence of strings
        Statistics to calculate.  One or more of: 'count', 'sum', 'com'
    bg_subtract: bool
        If true, estimate local background when calculating sum

    Returns
    -------
    dataframe : dask dataframe
        Each row consists of the statistics for one label.
        Index is `label`
        Columns are `count`, `sum` and `com_<n>` for n in range(image.ndim)
    """
    image = da.asarray(image)
    labels = da.asarray(labels)
    assert image.chunksize == labels.chunksize
    assert image.shape == labels.shape

    image_chunks = image.to_delayed().ravel()
    labels_chunks = labels.to_delayed().ravel()

    results = []
    for image_chunk, labels_chunk in zip(image_chunks, labels_chunks):
        offsets = np.array(image_chunk.key[1:]) * np.array(image.chunksize)
        result = dask.delayed(stats_chunk)(image_chunk, labels_chunk, desired_stats, offsets, bg_subtract)
        results.append(result)

    # All computation is delayed, so downstream comptutions need to know the format of the data.  If the meta
    # information is not specified, a single computation will be done (which could be expensive) at this point
    # to infer the metadata.
    columns = ['label']
    int_types = ['label']
    if 'count' in desired_stats:
        columns.append('count')
        int_types.append('count')
    if 'sum' in desired_stats:
        columns.append('sum')
    if 'com' in desired_stats:
        if 'sum' not in columns:
            columns.append('sum')
        columns.extend(['com_%d' % d for d in range(image.ndim)])
    df_meta = pd.DataFrame(columns=columns, dtype=np.float64)
    df_meta = df_meta.astype({t: np.int64 for t in int_types})
    dask_df = dd.from_delayed(results, meta=df_meta).groupby('label').sum()

    # Need to normalize to get actual center-of-mass columns.  The center-of-mass columns
    # returned by `stats_chunk` are weighted so that they can be combined across chunks
    # if a label appears in multiple chunks.
    for col in dask_df.columns:
        if col.startswith('com_'):
            dask_df[col] /= dask_df['sum']
    return dask_df


def stats_chunk(image_chunk, labels_chunk, desired_stats, offsets, bg_subtract):
    index = np.unique(labels_chunk)
    if index[0] == 0:
        index = index[1:]

    data = {'label': index}

    count, total = measurements._stats(image_chunk, labels_chunk, index)

    if bg_subtract:
        # TODO: Use median sigma-clipping from astropy package?
        clipped, _, _ = scipy.stats.sigmaclip(image_chunk)
        background = np.median(clipped)
        total -= background * count

    if 'count' in desired_stats:
        data['count'] = count
    if 'sum' in desired_stats or 'com' in desired_stats:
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
