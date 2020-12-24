"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.ndimage import measurements
import scipy.stats
from skimage import segmentation
import xarray as xr


def analyze(data, mask_nucleus, mask_cell, analyze_levels=None):
    mask_nucleus = mask_nucleus.squeeze(['round', 'channel'])
    mask_cell = mask_cell.squeeze(['round', 'channel'])

    assert data.chunks[2:] == mask_nucleus.chunks
    assert data.chunks[2:] == mask_cell.chunks

    nucleus_objs = [dask.delayed(find_objects)(c) for c in mask_nucleus.data.to_delayed().ravel()]
    cell_objs = [dask.delayed(find_objects)(c) for c in mask_cell.data.to_delayed().ravel()]

    frames_signal = []
    for rnd in data['round']:
        for channel in data['channel']:
            data_volume = data.sel(round=rnd, channel=channel)

            # TODO: Avoid the compute here
            encoding = data_volume['encoding'].compute(scheduler='synchronous').item()
            if encoding in {'combinatorial', 'DAPI', 'RNA', '', 'null', None}:
                continue

            frame = stats(data_volume.data, mask_nucleus, mask_cell, nucleus_objs, cell_objs, desired_stats=['sum'], levels=analyze_levels)
            frame['round'] = rnd.item()
            frame['channel'] = channel.item()
            frame['encoding'] = encoding
            frames_signal.append(frame)
    frames_signal = dd.concat(frames_signal)
    frames_signal.name = 'signal'

    ones = da.ones_like(data_volume)

    frames_stats = stats(ones, mask_nucleus, mask_cell, nucleus_objs, cell_objs, desired_stats=['count', 'com'])
    frames_stats.name = 'stats'

    return frames_signal, frames_stats

def find_objects(mask):
    relabelled, fmap, _ = segmentation.relabel_sequential(mask)
    objects = ndimage.find_objects(relabelled)
    return objects, fmap.in_values[1:]

def stats(image, mask_nucleus, mask_cell, nucleus_objs, cell_objs, desired_stats, bg_subtract=False, levels=None):
    """Calculate count, sum, and center-of-mass for each non-zero label.

    Parameters
    ----------
    image : n-d array
        Data from which to extract statistics about sums and centers of mass
    mask_nucleus: n-d array
        Labels of nucleus locations
    cell_nucleus: n-d array
        Labels of cells locations
    nucleus_objs: delayed object of (list of slices, array)
        Slices containing nucleus objects, and an array with slice labels.
    cell_objs: delayed object of (list of slices, array)
        Slices containing cell objects, and an array with slice labels.
    desired_stats : sequence of strings
        Statistics to calculate.  One or more of: 'count', 'sum', 'com'
    bg_subtract: bool
        If true, estimate local background when calculating sum
    levels: optional list of floats
        List of levels above which to count and sum pixels.

    Returns
    -------
    dataframe : dask dataframe
        Each row consists of the statistics for one label.
        Index is `label`
        Columns are `count`, `sum` and `com_<n>` for n in range(image.ndim)
    """
    image = da.asarray(image)
    mask_nucleus = da.asarray(mask_nucleus)
    mask_cell = da.asarray(mask_cell)

    assert image.chunks == mask_nucleus.chunks
    assert image.chunks == mask_cell.chunks

    image_chunks = image.to_delayed().ravel()
    # TODO: This is slow -- avoid this to_delayed.ravel for every round/channel
    mask_nucleus_chunks = mask_nucleus.to_delayed().ravel()
    mask_cell_chunks = mask_cell.to_delayed().ravel()

    results = []
    for image_chunk, nucleus_chunk, cell_chunk, nucleus_objs_chunk, cell_objs_chunk in zip(
        image_chunks, mask_nucleus_chunks, mask_cell_chunks, nucleus_objs, cell_objs):
        offsets = np.array(image_chunk.key[1:]) * np.array(image.chunksize)
        result = dask.delayed(stats_chunk_multi)(image_chunk, nucleus_chunk, cell_chunk, nucleus_objs_chunk, cell_objs_chunk,
                                                 desired_stats, offsets, bg_subtract, levels)
        results.append(result)

    # All computation is delayed, so downstream comptutions need to know the format of the data.  If the meta
    # information is not specified, a single computation will be done (which could be expensive) at this point
    # to infer the metadata.
    columns = ['label', 'kind']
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
    df_meta = df_meta.astype({'kind': object})
    dask_df = dd.from_delayed(results, meta=df_meta).groupby(['label', 'kind']).sum()

    # Need to normalize to get actual center-of-mass columns.  The center-of-mass columns
    # returned by `stats_chunk` are weighted so that they can be combined across chunks
    # if a label appears in multiple chunks.
    for col in dask_df.columns:
        if col.startswith('com_'):
            dask_df[col] /= dask_df['sum']
    return dask_df


def stats_chunk_multi(image_chunk, nucleus_chunk, cell_chunk, nucleus_objs_chunk, cell_objs_chunk, desired_stats, offsets, bg_subtract, levels=None):
    frame_nucleus = stats_chunk(image_chunk, nucleus_chunk, nucleus_objs_chunk, 'nucleus', desired_stats, offsets, bg_subtract, levels)
    frame_cell = stats_chunk(image_chunk, cell_chunk, cell_objs_chunk, 'cell', desired_stats, offsets, bg_subtract, levels)
    cell_body_chunk = cell_chunk.copy()
    cell_body_chunk[nucleus_chunk > 0] = 0
    frame_cell_body = stats_chunk(image_chunk, cell_body_chunk, cell_objs_chunk, 'cell_body', desired_stats, offsets, bg_subtract, levels)
    return pd.concat([frame_nucleus, frame_cell, frame_cell_body])

def stats_chunk(image_chunk, labels_chunk, objs_chunk, kind, desired_stats, offsets, bg_subtract, levels=None):
    objs, labels = objs_chunk

    data = {'label': labels, 'kind': kind}

    def stats(img, lbl):
        cnt = np.empty_like(labels, np.int64)
        tot = np.empty_like(labels, np.float32)
        for idx, obj in enumerate(objs):
            cnt_idx, tot_idx = measurements._stats(img[obj], lbl[obj], idx + 1)
            cnt[idx] = cnt_idx
            tot[idx] = tot_idx
        return cnt, tot

    count, total = stats(image_chunk, labels_chunk)

    # if bg_subtract:
    #     # TODO: Use median sigma-clipping from astropy package?
    #     clipped, _, _ = scipy.stats.sigmaclip(image_chunk)
    #     background = np.median(clipped)
    #     total -= background * count

    if 'count' in desired_stats:
        data['count'] = count
    if 'sum' in desired_stats or 'com' in desired_stats:
        data['sum'] = total

    if 'sum' in desired_stats and levels:
        for level in sorted(levels):
            labels_chunk[image_chunk < level] = 0
            count_level, total_level = stats(image_chunk - level, labels_chunk)
            #            if bg_subtract:
            #                total_level -= background * count_level
            data[f'count_{level}'] = cp.asnumpy(count_level)
            data[f'sum_{level}'] = cp.asnumpy(total_level)

    if 'com' in desired_stats:
        com = np.empty((len(objs), image_chunk.ndim), dtype=np.float32)
        for idx, obj in enumerate(objs):
            com_idx = measurements.center_of_mass(image_chunk[obj], labels_chunk[obj], idx + 1)
            obj_offset = np.array([o.start for o in obj])
            com[idx] = com_idx + obj_offset
        com += offsets
        com = com.T * total
        for dim in range(image_chunk.ndim):
            data[f'com_{dim}'] = com[dim]

    return pd.DataFrame(data)
