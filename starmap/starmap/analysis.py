"""Parallel computation of measurements over a labelled image."""
# pylint: disable=protected-access, unbalanced-tuple-unpacking
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import xarray as xr
from scipy import ndimage
from scipy.ndimage import measurements
from skimage import segmentation

KIND_DTYPE = pd.CategoricalDtype(["nucleus", "cell", "cell_body"])


def analyze(data, mask_nucleus, mask_cell, analyze_levels=None):
    """Analyze total signal with masks, optionally masking pixels below certain levels.

    Analysis is performed on cells, nuclei, and cells with nuclei removed.

    Parameters
    ----------
    data: xr.DataArray
        Raw signal data
    mask_nucleus: xr.DataArray
        Nucleus segment labels.
    mask_cell: xr.DataArray
        Cell segment labels.
    analyze_levels: array of int
        Optional signal levels to perform the analysis at (deprecated)

    Returns
    -------
    ddf_signal: dask.DataFrame
        index: kind (categorical), label (int64), level (int16), round (int64), channel (int64)
        columns: count (int32), sum (float32), encoding (string)
    ddf_stats: dask.DataFrame
        index: kind (categorical), label (int64)
        columns: count (int32), weight (float32), com_0 (float32), com_1 (float32), ...
    """

    analyze_levels = [0] if analyze_levels is None else [0] + list(analyze_levels)

    mask_nucleus = mask_nucleus.squeeze(["round", "channel"])
    mask_cell = mask_cell.squeeze(["round", "channel"])

    # This library works on dask-based arrays.  Change numpy-backed arrays
    # (chunks is None) to single-chunk dask arrays,
    if data.chunks is None:
        data = data.chunk(-1)
    if mask_nucleus.chunks is None:
        mask_nucleus = mask_nucleus.chunk(-1)
    if mask_cell.chunks is None:
        mask_cell = mask_cell.chunk(-1)

    # Regular chunking required for correct offset calculations.
    if not da.core._check_regular_chunks(
        data.chunks
    ):  # pylint: disable=protected-access
        raise ValueError(
            "Irregular chunking not supported, please call `.rechunk(...)` first."
        )

    assert data.chunks[2:] == mask_nucleus.chunks
    assert data.chunks[2:] == mask_cell.chunks

    # These data are lists of dask delayed objects representing label information for each chunk:
    #  (ndarray of labels, (list of object slices, list of object labels))
    nucleus_data = [
        (c, find_objects(c)) for c in mask_nucleus.data.to_delayed().ravel()
    ]
    cell_data = [(c, find_objects(c)) for c in mask_cell.data.to_delayed().ravel()]

    # Integer categorical support seems iffy with pyarrow.
    # https://github.com/apache/arrow/issues/1688#issuecomment-751128963
    # level_dtype = pd.CategoricalDtype(analyze_levels)
    level_dtype = np.int16
    ddf_signal = []

    # TODO: Remove hardcoded values.
    shape = (1, data.shape[1]) + (1,) * (data.ndim - 2)
    bg_subtraction = np.array([35, 100, 100, 0, 100], dtype=data.dtype)[: data.shape[1]]
    bg_subtraction = bg_subtraction.reshape(shape)
    data = xr.where(data > bg_subtraction, data - bg_subtraction, 0)

    for rnd in data["round"]:
        for channel in data["channel"]:
            data_volume = data.sel(round=rnd, channel=channel)

            # TODO: Avoid the compute here?
            encoding = data_volume["encoding"].compute(scheduler="synchronous").item()
            if encoding in {"combinatorial", "DAPI", "RNA", "", "null", None}:
                continue

            results = []
            image_chunks = data_volume.data.to_delayed().ravel()
            for image_chunk, nucleus_datum, cell_datum in zip(
                image_chunks, nucleus_data, cell_data
            ):
                result = dask.delayed(calc_sum_all)(
                    image_chunk, nucleus_datum, cell_datum, analyze_levels
                )
                results.append(result)

            meta = dd.utils.make_meta(
                [
                    ("label", np.int64),
                    ("kind", KIND_DTYPE),
                    ("level", level_dtype),
                    ("count", np.int32),
                    ("sum", np.float32),
                ]
            )
            ddf = dd.from_delayed(results, meta=meta)

            ddf = ddf.groupby(["kind", "label", "level"], observed=True).sum()

            ddf["round"] = rnd.item()
            ddf["channel"] = channel.item()
            ddf["encoding"] = encoding
            ddf_signal.append(ddf)

    ddf_signal = dd.concat(ddf_signal)
    ddf_signal.name = "signal"

    results = []
    for nucleus_datum, cell_datum in zip(nucleus_data, cell_data):
        chunk = nucleus_datum[0]
        offsets = np.array(chunk.key[1:]) * np.array(mask_nucleus.data.chunksize)
        result = dask.delayed(calc_com_all)(nucleus_datum, cell_datum, offsets)
        results.append(result)

    columns = [
        ("label", np.int64),
        ("kind", KIND_DTYPE),
        ("count", np.int32),
        ("weight", np.float32),
    ]
    columns.extend([(f"com_{d}", np.float32) for d in range(mask_nucleus.ndim)])
    meta = dd.utils.make_meta(columns)
    ddf_stats = dd.from_delayed(results, meta=meta)

    # Need to normalize to get actual center-of-mass columns.  The center-of-mass columns
    # returned are weighted so that they can be combined across chunks
    # if a label appears in multiple chunks.
    ddf_stats = ddf_stats.groupby(["kind", "label"], observed=True).sum()
    for col in ddf_stats.columns:
        if col.startswith("com_"):
            ddf_stats[col] /= ddf_stats["weight"]
    ddf_stats.name = "stats"

    return ddf_signal, ddf_stats


@dask.delayed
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


def calc_sum_all(image, nucleus_datum, cell_datum, levels):
    nucleus_chunk, nucleus_objs = nucleus_datum
    cell_chunk, cell_objs = cell_datum
    cell_body_chunk = cell_chunk.copy()
    cell_body_chunk[nucleus_chunk > 0] = 0

    df_nucleus = calc_sum("nucleus", image, nucleus_chunk, nucleus_objs, levels)
    df_cell = calc_sum("cell", image, cell_chunk, cell_objs, levels)
    df_cell_body = calc_sum("cell_body", image, cell_body_chunk, cell_objs, levels)
    return pd.concat([df_nucleus, df_cell, df_cell_body])


def calc_sum(kind, image, segments, objs_info, levels):
    objs, labels = objs_info

    count = np.empty(len(levels) * len(labels), np.int32)
    total = np.empty(len(levels) * len(labels), np.float32)
    for label_idx, (obj, label) in enumerate(zip(objs, labels)):
        img = image[obj]
        seg = segments[obj]
        for level_idx, level in enumerate(levels):
            idx = level_idx * len(labels) + label_idx
            seg = np.where(img > level, seg, 0)
            cnt, tot = measurements._stats(img, seg, label)
            count[idx] = cnt
            total[idx] = tot

    label_data = np.tile(labels, len(levels))
    level_data = np.repeat(levels, len(labels))
    data = {
        "label": label_data,
        "kind": kind,
        "level": level_data,
        "count": count,
        "sum": total,
    }
    # level_dtype = pd.CategoricalDtype(levels)
    level_dtype = np.int16
    return pd.DataFrame(data).astype({"kind": KIND_DTYPE, "level": level_dtype})


def calc_com_all(nucleus_datum, cell_datum, offsets):
    nucleus_chunk, nucleus_objs = nucleus_datum
    cell_chunk, cell_objs = cell_datum
    df_nucleus = calc_com("nucleus", nucleus_chunk, nucleus_objs, offsets)
    df_cell = calc_com("cell", cell_chunk, cell_objs, offsets)
    return pd.concat([df_nucleus, df_cell])


def calc_com(kind, segments, objs_info, offsets):
    # com is weighted by the sum
    objs, labels = objs_info

    count = np.empty(len(labels), np.int32)
    weight = np.empty(len(labels), np.float32)
    com = np.empty((len(labels), segments.ndim), dtype=np.float32)

    for label_idx, (obj, label) in enumerate(zip(objs, labels)):
        segments_idx = segments[obj]

        # Using weight=1 for each pixel.
        # TODO: Use data for weights.
        image_idx = np.ones(segments_idx.shape, dtype=np.int64)
        com_idx = measurements.center_of_mass(image_idx, segments_idx, label)
        # count_idx, weight_idx = measurements._stats(image_idx, segments_idx, label)
        count_idx = weight_idx = np.count_nonzero(segments_idx == label)

        count[label_idx] = count_idx
        weight[label_idx] = count_idx

        obj_offset = np.array([o.start for o in obj])
        com[label_idx] = weight_idx * (com_idx + obj_offset + offsets)

    data = {"label": labels, "kind": kind, "count": count, "weight": weight}
    for dim in range(segments.ndim):
        data[f"com_{dim}"] = com[:, dim]

    return pd.DataFrame(data).astype({"kind": KIND_DTYPE})
