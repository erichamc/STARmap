"""Parallel computation of measurements over a labelled image."""
from itertools import cycle

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.ndimage import measurements
from skimage import segmentation

KIND_DTYPE = pd.CategoricalDtype(["nucleus", "cell", "cell_body"])


def analyze(image, mask_nucleus, mask_cell, skip_encodings=None):
    """Analyze total signal with masks, optionally masking pixels below certain levels.

    Analysis is performed on cells, nuclei, and cells with nuclei removed.

    Parameters
    ----------
    image: xr.DataArray
        Raw signal data
    mask_nucleus: xr.DataArray
        Nucleus segment labels.
    mask_cell: xr.DataArray
        Cell segment labels.

    Returns
    -------
    ddf_signal: dask.DataFrame
        index: segment
        columns: kind, round, channel, count, sum
    ddf_stats: dask.DataFrame
        index: segment
        columns: kind, count, weight, com_0, com_1, ...
    """
    assert image.dims[:2] == ("round", "channel")
    assert image.dims[2:] == mask_nucleus.dims
    assert image.dims[2:] == mask_cell.dims

    rounds = image["round"].values
    channels = image["channel"].values

    skip_array = None
    if skip_encodings is not None:
        skip_array = image["encoding"].isin(list(skip_encodings)).values

    image = da.asanyarray(image)
    mask_nucleus = da.asanyarray(mask_nucleus)
    mask_cell = da.asanyarray(mask_cell)

    if not da.core._check_regular_chunks(image.chunks):
        raise ValueError(
            "Irregular chunking not supported, please call `.rechunk(...)` first."
        )

    assert image.chunks[2:] == mask_nucleus.chunks
    assert image.chunks[2:] == mask_cell.chunks

    image = image.rechunk({0: 1, 1: -1})

    # Note that image has round and channel dimensions, while the
    # masks do not.
    image_chunks = image.to_delayed().flatten()
    mask_nucleus_chunks = mask_nucleus.to_delayed().flatten()
    mask_cell_chunks = mask_cell.to_delayed().flatten()

    mask_indices = np.ndindex(*mask_nucleus.numblocks)
    mask_block_iter = zip(mask_nucleus_chunks, mask_cell_chunks, mask_indices)
    ddf_com = [dask.delayed(analyze_com_chunk)(*args) for args in mask_block_iter]
    ddf_com = dd.from_delayed(ddf_com, meta=make_meta_com(image.ndim - 2))

    # The data is small, so can fit in memory for the groupby and cross-chunk
    # COM calculation.
    ddf_com = ddf_com.repartition(npartitions=1)
    ddf_com = ddf_com.groupby(["segment", "kind"], observed=True).sum()
    ddf_com = ddf_com.reset_index().set_index("segment")
    com_cols = ["kind", "count"]
    for dim in range(mask_nucleus.ndim):
        col = f"com_{dim}"
        com_cols.append(col)
        ddf_com[col] /= ddf_com["count"].astype(np.float32)
    ddf_com = ddf_com[com_cols]

    image_indices = np.ndindex(*image.numblocks)
    signal_block_iter = zip(
        image_chunks, cycle(mask_nucleus_chunks), cycle(mask_cell_chunks), image_indices
    )
    ddf_signal = []
    for img_chunk, nuc_chunk, cell_chunk, img_idx in signal_block_iter:
        rnd = img_idx[0]
        # channel_mask is a bool array of size image.shape[1] (nchannels)
        channel_mask = None if skip_array is None else skip_array[rnd]
        if channel_mask is not None and channel_mask.all():
            continue  # skip all channels in this round
        ddf_signal_chunk = dask.delayed(analyze_signal_chunk)(
            img_chunk, nuc_chunk, cell_chunk, rounds[rnd], channels, channel_mask
        )
        ddf_signal.append(ddf_signal_chunk)

    signal_meta = make_meta_signal()
    ddf_signal = dd.from_delayed(ddf_signal, meta=make_meta_signal())

    # The data is small, so can fit in memory for the cross-chunk sum.
    ddf_signal = ddf_signal.repartition(npartitions=1)
    groupby = ["segment", "kind", "round", "channel"]
    ddf_signal = ddf_signal.groupby(groupby, observed=True).sum()
    ddf_signal = ddf_signal.reset_index().set_index("segment")
    ddf_signal = ddf_signal[["kind", "round", "channel", "sum"]]
    return ddf_com, ddf_signal.astype(signal_meta.dtypes)


def make_meta_com(ndim):
    meta_com = [("count", np.int32)]
    for d in range(ndim):
        meta_com.append((f"com_{d}", np.float32))
    meta_com.append(("kind", KIND_DTYPE))
    return dd.utils.make_meta(meta_com, index=pd.Int64Index([0], name="segment"))


def make_meta_signal():
    return dd.utils.make_meta(
        [
            ("sum", np.float32),
            ("channel", np.int8),
            ("kind", KIND_DTYPE),
            ("round", np.int8),
        ],
        index=pd.Int64Index([0], name="segment"),
    )


def analyze_com_chunk(nucleus, cell, idx_chunk):
    cell_body = cell.copy()
    cell_body[nucleus > 0] = 0

    offsets = np.multiply(idx_chunk, nucleus.shape)

    df_n = analyze_com_mask(nucleus, offsets)
    df_c = analyze_com_mask(cell, offsets)
    df_cb = analyze_com_mask(cell_body, offsets)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    return pd.concat([df_n, df_c, df_cb]).astype({"kind": KIND_DTYPE})


def analyze_com_mask(mask, offsets):
    objs, segments = find_objects(mask)

    count = np.empty(len(segments), np.int32)
    com = np.empty((len(segments), mask.ndim), dtype=np.float32)

    for idx_obj, (obj, segment) in enumerate(zip(objs, segments)):
        mask_idx = mask[obj]

        count_idx = np.count_nonzero(mask_idx == segment)
        count[idx_obj] = count_idx

        image_ones = np.ones(mask_idx.shape, dtype=np.int64)
        com_idx = measurements.center_of_mass(image_ones, mask_idx, segment)

        obj_offset = np.array([o.start for o in obj])
        com[idx_obj] = count_idx * (com_idx + obj_offset + offsets)

    data = {"count": count}
    for d in range(com.shape[1]):
        data[f"com_{d}"] = com[:, d]

    return pd.DataFrame(data, index=pd.Int64Index(segments, name="segment"))


def analyze_signal_chunk(
    image, nucleus, cell, rnd, orig_channels=None, channel_mask=None
):
    cell_body = cell.copy()
    cell_body[nucleus > 0] = 0

    df_n = analyze_signal_mask(image, nucleus, orig_channels, channel_mask)
    df_c = analyze_signal_mask(image, cell, orig_channels, channel_mask)
    df_cb = analyze_signal_mask(image, cell_body, orig_channels, channel_mask)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    df = pd.concat([df_n, df_c, df_cb])
    df["round"] = np.int8(rnd)

    return df.astype({"kind": KIND_DTYPE})


def analyze_signal_mask(image, mask, orig_channels=None, channel_mask=None):
    assert image.shape[0] == 1

    objs, segments = find_objects(mask)

    total = np.empty(len(segments), np.float32)
    df = []
    for channel in range(image.shape[1]):
        if channel_mask is not None and channel_mask[channel]:
            continue
        img_chan = image[0, channel]
        for idx_obj, (obj, segment) in enumerate(zip(objs, segments)):
            total[idx_obj] = measurements.sum(
                img_chan[obj], labels=mask[obj], index=segment
            )
        chn = orig_channels[channel] if orig_channels is not None else channel
        df_channel = pd.DataFrame(
            {"sum": total, "channel": np.int8(chn)},
            index=pd.Int64Index(segments, name="segment"),
        )
        df.append(df_channel)
    return pd.concat(df)


def find_objects(mask):
    """Find object bounding boxes.

    Returns
    -------
    objects: list of tuples of slices
        Object bounding boxes as tuples of slices
    labels: list of int
        List of labels for the `objects` list.
    """
    # Need to relabel sequentially to `objects` will length len(labels).
    # Otherwise `objects` will have length of max(label), which can be huge.
    relabelled, fmap, _ = segmentation.relabel_sequential(mask)
    objects = ndimage.find_objects(relabelled)
    return objects, fmap.in_values[1:]
