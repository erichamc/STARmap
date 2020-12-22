"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import scipy.stats
import xarray as xr


def analyze(data, mask_nucleus, mask_cell, analyze_levels=None):
    mask_nucleus = mask_nucleus.squeeze()
    mask_cell = mask_cell.squeeze()

    mask_cell_body_da = mask_cell.data.copy()
    mask_cell_body_da[mask_nucleus.data > 0] = 0
    mask_cell_body = xr.DataArray(mask_cell_body_da,
                                  dims=mask_cell.dims,
                                  coords=mask_cell.coords,
                                  attrs=mask_cell.attrs)

    chunks = {'kind': -1}  # Single-chunk in mask kind dimension
    for dim, chunks_dim in zip(data.dims, data.chunks):
        if dim in {'z', 'y', 'x'}:
            chunks[dim] = chunks_dim[0]

    kinds = ['nucleus', 'cell', 'cell_body']
    masks = xr.concat([mask_nucleus, mask_cell, mask_cell_body], dim='kind')
    masks = masks.chunk(chunks)

    frames_signal = []
    for rnd in data['round']:
        for channel in data['channel']:
            data_volume = data.sel(round=rnd, channel=channel)

            # TODO: Avoid the compute here
            encoding = data_volume['encoding'].compute(scheduler='synchronous').item()
            if encoding in {'combinatorial', 'DAPI', 'RNA', '', 'null', None}:
                continue

            frame = stats(data_volume, masks, kinds=kinds, desired_stats=['sum'], levels=analyze_levels)
            frame['round'] = rnd.item()
            frame['channel'] = channel.item()
            frame['encoding'] = encoding
            frames_signal.append(frame)
    frames_signal = dd.concat(frames_signal)
    frames_signal.name = 'signal'

    ones = xr.ones_like(masks[0], dtype=np.float)

    frames_stats = stats(ones, masks, kinds, desired_stats=['count', 'com'])
    frames_stats.name = 'stats'

    return frames_signal, frames_stats


def stats(image, multi_labels, kinds, desired_stats, bg_subtract=False, levels=None):
    """Calculate count, sum, and center-of-mass for each non-zero label.

    Parameters
    ----------
    image : n-d array
        Data from which to extract statistics about sums and centers of mass
    multi_labels : (n+1)-d array of integers
        The first dimension is the diffent kinds of labels.  Each kind must be the same size as `image`.
        Statistics are calculated for a group of pixels with the same non-zero label.
    kinds : array of str
        Names for the 1st dimension of multi_labels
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
    multi_labels = da.asarray(multi_labels)

    if not da.core._check_regular_chunks(image.chunks):  # pylint: disable=protected-access
        raise ValueError('Irregular chunking not supported, please call `.rechunk(...)` first.')
    if not da.core._check_regular_chunks(multi_labels.chunks):  # pylint: disable=protected-access
        raise ValueError('Irregular chunking not supported, please call `.rechunk(...)` first.')

    assert image.chunksize == multi_labels.chunksize[1:]
    assert image.shape == multi_labels.shape[1:]

    image_chunks = image.to_delayed().ravel()
    multi_labels_chunks = multi_labels.to_delayed().ravel()

    results = []
    for image_chunk, multi_labels_chunk in zip(image_chunks, multi_labels_chunks):
        offsets = np.array(image_chunk.key[1:]) * np.array(image.chunksize)
        result = dask.delayed(stats_chunk_multi)(image_chunk, multi_labels_chunk, kinds, desired_stats, offsets,
                                                 bg_subtract, levels)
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


def stats_chunk_multi(image_chunk, multi_labels_chunk, kinds, desired_stats, offsets, bg_subtract, levels=None):
    import cupy as cp
    image_chunk = cp.asarray(image_chunk)
    frames = []
    for (labels_chunk, kind) in zip(multi_labels_chunk, kinds):
        labels_chunk = cp.asarray(labels_chunk)
        frame = stats_chunk(image_chunk, labels_chunk, kind, desired_stats, offsets, bg_subtract, levels)
        frames.append(frame)
    return pd.concat(frames)


def stats_chunk(image_chunk, labels_chunk, kind, desired_stats, offsets, bg_subtract, levels=None):
    import cupy as cp
    from cupyimg.scipy.ndimage import measurements

    image_chunk = cp.asarray(image_chunk)
    labels_chunk = cp.asarray(labels_chunk)

    index = cp.unique(labels_chunk)
    if index[0] == 0:
        index = index[1:]

    data = {'label': cp.asnumpy(index), 'kind': kind}

    # count, total = measurements._stats(image_chunk, labels_chunk, index)
    # count = measurements.sum(cp.ones_like(image_chunk), labels_chunk, index).astype(np.int64)
    # total = measurements.sum(image_chunk, labels_chunk, index)
    mean, count = measurements._ndimage_mean_kernel_2(image_chunk, labels_chunk, index, return_count=True)
    count = count.astype(np.int64)
    total = mean * count

    count = cp.asnumpy(count)
    total = cp.asnumpy(total)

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
        for level in levels:
            labels_level = labels_chunk.copy()
            labels_level[image_chunk < level] = 0
            # count_level = measurements.sum(cp.ones_like(image_chunk), labels_level, index).astype(np.int64)
            # total_level = measurements.sum(image_chunk, labels_level, index)
            mean_level, count_level = measurements._ndimage_mean_kernel_2(image_chunk - level,
                                                                          labels_level,
                                                                          index,
                                                                          return_count=True)
            count_level = count_level.astype(np.int64)
            total_level = mean_level * count_level

            #            if bg_subtract:
            #                total_level -= background * count_level
            data[f'count_{level}'] = cp.asnumpy(count_level)
            data[f'sum_{level}'] = cp.asnumpy(total_level)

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
