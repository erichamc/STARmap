"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy.ndimage import measurements
import scipy.stats
import xarray as xr


def analyze(data, mask_nucleus, mask_cell, analyze_levels=None):
    mask_cell_body_da = mask_cell.data.copy()
    mask_cell_body_da[mask_nucleus.data > 0] = 0
    mask_cell_body = xr.DataArray(mask_cell_body_da,
                                  dims=mask_cell.dims,
                                  coords=mask_cell.coords,
                                  attrs=mask_cell.attrs)

    data = data.chunk({'x': 256, 'y': 256})
    chunks = {}
    for dim, chunks_dim in zip(data.dims, data.chunks):
        if dim in {'z', 'y', 'x'}:
            chunks[dim] = chunks_dim[0]

    mask_nucleus = mask_nucleus.chunk(chunks)
    mask_cell = mask_cell.chunk(chunks)
    mask_cell_body = mask_cell_body.chunk(chunks)

    masks = {'nucleus': mask_nucleus, 'cell': mask_cell, 'cell_body': mask_cell_body}

    frames = {'signal': {'nucleus': [], 'cell': [], 'cell_body': []}, 'stats': {}}

    for rnd in data['round']:
        for channel in data['channel']:
            data_volume = data.sel(round=rnd, channel=channel)

            # TODO: Avoid the compute here
            encoding = data_volume['encoding'].compute(scheduler='synchronous').item()

            for kind, mask in masks.items():
                frame = stats(data_volume, mask, desired_stats=['sum'], bg_subtract=True, levels=analyze_levels)
                frame['round'] = rnd.item()
                frame['channel'] = channel.item()
                frame['encoding'] = encoding
                frames['signal'][kind].append(frame)

    ones = da.ones_like(mask_nucleus, dtype=np.float)

    for kind, mask in masks.items():
        frames['signal'][kind] = dd.concat(frames['signal'][kind])
        frames['signal'][kind].name = f'signal_{kind}'

        frames['stats'][kind] = stats(ones, mask, desired_stats=['count', 'com'], bg_subtract=False)
        frames['stats'][kind].name = f'stats_{kind}'

    results = []
    for ana in ['signal', 'stats']:
        for kind in ['nucleus', 'cell', 'cell_body']:
            results.append(frames[ana][kind])
    return results


def stats(image, labels, desired_stats, bg_subtract, levels=None):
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
        result = dask.delayed(stats_chunk)(image_chunk, labels_chunk, desired_stats, offsets, bg_subtract, levels)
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
        if levels:
            for level in levels:
                columns.append(f'count_{level}')
                int_types.append(f'count_{level}')
                columns.append(f'sum_{level}')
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


def stats_chunk(image_chunk, labels_chunk, desired_stats, offsets, bg_subtract, levels=None):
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

    if 'sum' in desired_stats and levels:
        labels_level = labels_chunk.copy()
        for level in levels:
            labels_level[image_chunk < level] = 0
            count_level, total_level = measurements._stats(image_chunk, labels_level, index)
            if bg_subtract:
                total_level -= background * count_level
            data[f'count_{level}'] = count_level
            data[f'sum_{level}'] = total_level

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
