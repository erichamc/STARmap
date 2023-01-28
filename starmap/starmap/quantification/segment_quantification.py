"""Parallel computation of measurements over a labelled image."""
import itertools

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd

KIND_DTYPE = pd.CategoricalDtype(["nucleus", "cell", "cell_body"])
FAST_DTYPES = {
    np.dtype(d) for d in ["int32", "float16", "float32", "float64", "uint32", "uint64"]
}

def quantify_com_seg(segments):
    """Analyze the center of mass for the given segments.

    Parameters
    ----------
    segments: array with spatial dims
        Cell segment labels.

    Returns
    -------
    ddf_stats: dask.DataFrame
        index: kind, segment
        columns: count, weight, com_0, com_1, ...
    """
    assert cell.dtype in FAST_DTYPES
    cell = da.asarray(cell)

    slices = da.core.slices_from_chunks(cell.chunks)
    cell_chunks = cell.blocks.ravel()
    offsets = [tuple(c.start for c in aslice) for aslice in slices]

    block_iter = zip(cell_chunks, offsets)
    ddf_com = [dask.delayed(analyze_com_seg_chunk)(c, o) for c, o in block_iter]
    com_meta = make_meta_com(cell.ndim)
    ddf_com = dd.from_delayed(ddf_com, meta=com_meta)

    # The data is small, so can fit in memory for the groupby and cross-chunk
    # COM calculation.
    ddf_com = ddf_com.groupby(["kind", "segment"], observed=True).sum()

    for dim in range(cell.ndim):
        ddf_com[f"com_{dim}"] /= ddf_com["count"].astype(np.float32)

    return ddf_com

def quantify_com(nucleus, cell):
    """Analyze the center of mass for the given segments.

    Parameters
    ----------
    nucleus: array with spatial dims
        Nucleus segment labels.
    cell: array with spatial dims
        Cell segment labels.

    Returns
    -------
    ddf_stats: dask.DataFrame
        index: kind, segment
        columns: count, weight, com_0, com_1, ...
    """
    assert nucleus.dtype in FAST_DTYPES
    assert cell.dtype in FAST_DTYPES

    nucleus = da.asarray(nucleus)
    cell = da.asarray(cell)
    assert nucleus.chunks == cell.chunks

    slices = da.core.slices_from_chunks(nucleus.chunks)
    nucleus_chunks = nucleus.blocks.ravel()
    cell_chunks = cell.blocks.ravel()
    offsets = [tuple(c.start for c in aslice) for aslice in slices]

    block_iter = zip(nucleus_chunks, cell_chunks, offsets)
    ddf_com = [dask.delayed(analyze_com_chunk)(n, c, o) for n, c, o in block_iter]
    com_meta = make_meta_com(nucleus.ndim)
    ddf_com = dd.from_delayed(ddf_com, meta=com_meta)

    # The data is small, so can fit in memory for the groupby and cross-chunk
    # COM calculation.
    ddf_com = ddf_com.groupby(["kind", "segment"], observed=True).sum()

    for dim in range(nucleus.ndim):
        ddf_com[f"com_{dim}"] /= ddf_com["count"].astype(np.float32)

    return ddf_com


def make_meta_com(ndim):
    meta_com = [("count", np.int32)]
    for d in range(ndim):
        meta_com.append((f"com_{d}", np.float32))
    meta_com.append(("kind", KIND_DTYPE))
    return dd.utils.make_meta(meta_com, index=pd.Int64Index([0], name="segment"))

def analyze_com_seg_chunk(cell, offset):
    import cupy as cp

    cell = cp.asarray(cell)

    df_c = analyze_com_mask(cell, offset)

    df_c["kind"] = "cell"

    return df_c.astype({"kind": KIND_DTYPE})


def analyze_com_chunk(nucleus, cell, offset):
    import cupy as cp

    nucleus = cp.asarray(nucleus)
    cell = cp.asarray(cell)

    df_n = analyze_com_mask(nucleus, offset)
    df_c = analyze_com_mask(cell, offset)
    cell[nucleus > 0] = 0  # OK to modify because it is a local copy
    df_cb = analyze_com_mask(cell, offset)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    return pd.concat([df_n, df_c, df_cb]).astype({"kind": KIND_DTYPE})


def analyze_com_mask(mask, offset):
    import cupy as cp
    from cupyx.scipy import ndimage

    index = cp.unique(mask)
    if index[0] == 0:  # Do not analyze background pixels
        index = index[1:]
    index_np = cp.asnumpy(index)

    if index_np.size == 0:
        # If the mask is empty, do not run any computation.
        # Also, center_of_mass will return an empty list in this case, not
        # a list of size mask.ndim that the code expects.)
        # NOTE: Keep columns in the same order
        data = {"count": []}
        for dim in range(mask.ndim):
            data[f"com_{dim}"] = []
    else:
        # Bool triggers slow CUDA path, so use a dtype that takes fast-path.
        mask_bool32 = (mask > 0).astype(cp.int32)
        count = ndimage.sum_labels(mask_bool32, mask, index)
        count = count.astype(np.int32)

        com = ndimage.center_of_mass(mask, mask, index)
        com = cp.asarray(com)

        data = {"count": cp.asnumpy(count)}
        for dim in range(mask.ndim):
            com_dim = count * (com[:, dim] + offset[dim])
            data[f"com_{dim}"] = cp.asnumpy(com_dim.astype(cp.float32))

    return pd.DataFrame(data, index=pd.Int64Index(index_np, name="segment"))


def quantify_signal(image, nucleus, cell):
    """Analyze total signal with masks.

    Analysis is performed on cells, nuclei, and cells with nuclei removed.

    Parameters
    ----------
    image: array with dims: round, channel, spatial dims
        Raw signal data
    nucleus: array with spatial dims
        Nucleus segment labels.
    cell: array with spatial dims
        Cell segment labels.

    Returns
    -------
    ddf_signal: dask.DataFrame
        index: kind, round, channel, segment
        columns: sum
    """
    assert nucleus.dtype in FAST_DTYPES
    assert cell.dtype in FAST_DTYPES
    if image.dtype == np.uint16:
        image = image.astype(np.float32)
    else:
        assert image.dtype in FAST_DTYPES

    image = da.asarray(image).rechunk({0: 1, 1: -1})
    nucleus = da.asarray(nucleus)
    cell = da.asarray(cell)

    assert nucleus.chunks == cell.chunks
    assert image.chunks[2:] == cell.chunks

    image_chunks = image.blocks.ravel()
    nucleus_chunks = nucleus.blocks.ravel()
    cell_chunks = cell.blocks.ravel()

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
            image_chunk, nucleus_chunk, cell_chunk, rnd
        )
        ddf_signal.append(ddf_signal_chunk)

    signal_meta = make_meta_signal()
    ddf_signal = dd.from_delayed(ddf_signal, meta=signal_meta)

    # The data is small, so can fit in memory for the cross-chunk sum.
    groupby = ["kind", "round", "channel", "segment"]
    ddf_signal = ddf_signal.groupby(groupby, observed=True).sum()
    return ddf_signal["sum"]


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


def analyze_signal_chunk(image, nucleus, cell, rnd):
    import cupy as cp

    image = cp.asarray(image)

    nucleus = cp.asarray(nucleus)
    df_n = analyze_signal_mask(image, nucleus)

    cell = cp.asarray(cell)
    df_c = analyze_signal_mask(image, cell)

    cell[nucleus > 0] = 0  # OK to modify because it is a local copy.
    df_cb = analyze_signal_mask(image, cell)

    df_n["kind"] = "nucleus"
    df_c["kind"] = "cell"
    df_cb["kind"] = "cell_body"

    df = pd.concat([df_n, df_c, df_cb])
    df["round"] = np.int8(rnd)

    return df.astype({"kind": KIND_DTYPE})


def analyze_signal_mask(image, mask):
    assert image.shape[0] == 1

    import cupy as cp
    from cupyx.scipy import ndimage

    index = cp.unique(mask)
    assert index[0] == 0
    index = index[1:]
    index_np = cp.asnumpy(index)

    df = []
    for channel in range(image.shape[1]):
        total = ndimage.sum_labels(image[0, channel], mask, index)
        total = cp.asnumpy(total.astype(cp.float32))
        df_channel = pd.DataFrame(
            {"sum": total, "channel": np.int8(channel)},
            index=pd.Int64Index(index_np, name="segment"),
        )
        df.append(df_channel)
    return pd.concat(df)
