"""Module for calling dots using an analysis dataframe."""

import dask.dataframe as dd
import numpy as np
import pandas as pd
from dask.dataframe.utils import make_meta

from starmap import io


def write_all_annotations(df_coords, path, genes, resolution=None, shape=None):
    """For each gene, writes neuroglancer point annotation set with locations."""
    df_full = df_coords[["gene", "z", "y", "x"]]
    grouped = df_full.groupby("gene")  # gene == None is skipped by groupby
    if isinstance(df_full, dd.DataFrame):
        meta = make_meta(
            (None, str), index=pd.CategoricalIndex(categories=genes, name="gene")
        )
        result = grouped.apply(
            write_point_annotations,
            path=path,
            resolution=resolution,
            shape=shape,
            meta=meta,
        )
    else:
        result = grouped.apply(
            write_point_annotations, path=path, resolution=resolution, shape=shape
        )
    # The filter (against our None return value) is needed in dask for https://github.com/dask/dask/issues/6873
    return result[~result.isna()]


def write_point_annotations(frame, path, resolution, shape):
    """Writes a single neuroglancer point annotation set."""
    if len(frame.index) == 0:
        return None

    # Randomize the order of points, as neuroglancer will subsample by taking the first
    # N entries.  Note that this is in-place and won't allocate additional memory.
    frame = frame.sample(frac=1)

    # The gene column should the same for the whole frame.
    genes = frame["gene"].unique()
    assert len(genes) == 1
    gene = genes[0]
    path = io.join(path, gene)

    ids = frame.index.to_list()
    coords_xyz = frame[["x", "y", "z"]].to_numpy()

    if resolution is not None:
        resolution_xyz = resolution[::-1]
    else:
        resolution_xyz = frame.attrs["resolution"][::-1]

    if shape is not None:
        shape_xyz = shape[::-1]
    else:
        shape_xyz = frame.attrs["shape"][::-1]

    from starmap import annotations

    annotations.write_point_annotations(
        ids, coords_xyz, resolution_xyz, shape_xyz, path
    )
    return path


def sort_and_max_idx_4(values):
    """Sort network for size-4 list.  Faster than using typical sorting.

    Speeds up round calling by 2x.
    """
    indices = np.array([0, 1, 2, 3])
    if values[0] < values[1]:
        values[[0, 1]] = values[[1, 0]]
        indices[[0, 1]] = indices[[1, 0]]
    if values[2] < values[3]:
        values[[2, 3]] = values[[3, 2]]
        indices[[2, 3]] = indices[[3, 2]]
    if values[0] < values[2]:
        values[[0, 2]] = values[[2, 0]]
        indices[[0, 2]] = indices[[2, 0]]
    if values[1] < values[3]:
        values[[1, 3]] = values[[3, 1]]
    if values[1] < values[2]:
        values[[1, 2]] = values[[2, 1]]
    return indices[0]
