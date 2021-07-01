"""Parallel computation of measurements over a labelled image."""
import functools
import itertools
import operator

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.ndimage import measurements
from skimage import segmentation

KIND_DTYPE = pd.CategoricalDtype(["nucleus", "cell", "cell_body"])


def quantify_segments(image, mask_nucleus, mask_cell, skip=None):
    """Analyze total signal with masks, optionally masking pixels below certain levels.

    Analysis is performed on cells, nuclei, and cells with nuclei removed.

    Parameters
    ----------
    image: array with dims: round, channel, spatial dims
        Raw signal data
    mask_nucleus: array with spatial dims
        Nucleus segment labels.
    mask_cell: array with spatial dims
        Cell segment labels.
    skip: list or set of tuples
        Tuples represent (rnd, channel) combinations that should be skipped

    Returns
    -------
    ddf_signal: dask.DataFrame
        index: segment
        columns: kind, round, channel, count, sum
    ddf_stats: dask.DataFrame
        index: segment
        columns: kind, count, weight, com_0, com_1, ...
    """
    assert image.shape[2:] == mask_nucleus.shape
    assert image.shape[2:] == mask_cell.shape

    image = da.asarray(image)
    mask_nucleus = da.asarray(mask_nucleus)
    mask_cell = da.asarray(mask_cell)

    assert image.chunks[2:] == mask_nucleus.chunks
    assert image.chunks[2:] == mask_cell.chunks

    ddf_com = quantify_com(mask_nucleus, mask_cell)

    image = image.rechunk({0: 1, 1: -1})
    ddf_signal = quantify_signal(image, mask_nucleus, mask_cell, skip)

    return ddf_com, ddf_signal


def quantify_com(nucleus, cell):
    assert nucleus.chunks == cell.chunks

    slices = da.core.slices_from_chunks(nucleus.chunks)
    nucleus_chunks = map(functools.partial(operator.getitem, nucleus), slices)
    cell_chunks = map(functools.partial(operator.getitem, cell), slices)
    offsets = [tuple(c.start for c in aslice) for aslice in slices]

    block_iter = zip(nucleus_chunks, cell_chunks, offsets)
    ddf_com = [dask.delayed(analyze_com_chunk)(n, c, o) for n, c, o in block_iter]
    com_meta = make_meta_com(nucleus.ndim)
    ddf_com = dd.from_delayed(ddf_com, meta=com_meta)

    # The data is small, so can fit in memory for the groupby and cross-chunk
    # COM calculation.
    ddf_com = ddf_com.repartition(npartitions=1)
    ddf_com = ddf_com.groupby(["segment", "kind"], observed=True).sum()

    for dim in range(nucleus.ndim):
        ddf_com[f"com_{dim}"] /= ddf_com["count"].astype(np.float32)

    return ddf_com.reset_index()


def make_meta_com(ndim):
    meta_com = [("count", np.int32)]
    for d in range(ndim):
        meta_com.append((f"com_{d}", np.float32))
    meta_com.append(("kind", KIND_DTYPE))
    return dd.utils.make_meta(meta_com, index=pd.Int64Index([0], name="segment"))


def analyze_com_chunk(nucleus, cell, offset):
    cell_body = cell.copy()
    cell_body[nucleus > 0] = 0

    df_n = analyze_com_mask(nucleus, offset)
    df_c = analyze_com_mask(cell, offset)
    df_cb = analyze_com_mask(cell_body, offset)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    return pd.concat([df_n, df_c, df_cb]).astype({"kind": KIND_DTYPE})


def analyze_com_mask(mask, offset):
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
        com[idx_obj] = count_idx * (com_idx + obj_offset + offset)

    data = {"count": count}
    for d in range(com.shape[1]):
        data[f"com_{d}"] = com[:, d]

    return pd.DataFrame(data, index=pd.Int64Index(segments, name="segment"))


def quantify_signal(image, nucleus, cell, skip=None):
    assert nucleus.chunks == cell.chunks
    assert image.chunks[2:] == cell.chunks

    image_slices = da.core.slices_from_chunks(image.chunks)
    mask_slices = da.core.slices_from_chunks(nucleus.chunks)

    image_chunks = map(functools.partial(operator.getitem, image), image_slices)
    nucleus_chunks = map(functools.partial(operator.getitem, nucleus), mask_slices)
    cell_chunks = map(functools.partial(operator.getitem, cell), mask_slices)

    # Masks do not have cell/round dimension, so they need to be cycled when we
    # iterate over image chunks.
    nucleus_chunks = itertools.cycle(nucleus_chunks)
    cell_chunks = itertools.cycle(cell_chunks)

    image_indices = np.ndindex(*image.numblocks)

    block_iter = zip(image_indices, image_chunks, nucleus_chunks, cell_chunks)
    ddf_signal = []
    for image_index, image_chunk, nucleus_chunk, cell_chunk in block_iter:
        rnd = image_index[0]
        ddf_signal_chunk = dask.delayed(analyze_signal_chunk)(
            image_chunk, nucleus_chunk, cell_chunk, rnd, skip
        )
        ddf_signal.append(ddf_signal_chunk)

    signal_meta = make_meta_signal()
    ddf_signal = dd.from_delayed(ddf_signal, meta=signal_meta)

    # The data is small, so can fit in memory for the cross-chunk sum.
    ddf_signal = ddf_signal.repartition(npartitions=1)
    groupby = ["segment", "kind", "round", "channel"]
    ddf_signal = ddf_signal.groupby(groupby, observed=True).sum()

    ddf_signal = ddf_signal.reset_index()

    return ddf_signal.astype({"round": np.int8, "channel": np.int8})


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


def analyze_signal_chunk(image, nucleus, cell, rnd, skip):
    cell_body = cell.copy()
    cell_body[nucleus > 0] = 0

    df_n = analyze_signal_mask(image, nucleus, rnd, skip)
    df_c = analyze_signal_mask(image, cell, rnd, skip)
    df_cb = analyze_signal_mask(image, cell_body, rnd, skip)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    df = pd.concat([df_n, df_c, df_cb])
    df["round"] = np.int8(rnd)

    return df.astype({"kind": KIND_DTYPE})


def analyze_signal_mask(image, mask, rnd, skip):
    assert image.shape[0] == 1

    objs, segments = find_objects(mask)

    total = np.empty(len(segments), np.float32)
    df = []
    for channel in range(image.shape[1]):
        if skip is not None and (rnd, channel) in skip:
            continue
        img_chan = image[0, channel]
        for idx_obj, (obj, segment) in enumerate(zip(objs, segments)):
            total[idx_obj] = measurements.sum(
                img_chan[obj], labels=mask[obj], index=segment
            )
        df_channel = pd.DataFrame(
            {"sum": total, "channel": np.int8(channel)},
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
