"""Method to match points to convex hulls."""
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd


def join(ddf_coords, segments):
    """Spatial join of points and convex hulls to find the cell id for each feature id.

    A convex hull projection is created in each pair of dimensions, and a dot is joined
    to a cell if it appears in all 3 projections.

    Parameters
    ----------
    df_coords : dask.DataFrame
        Feature coordinates in columns: z, y, x
        Each partition of a dask.DataFrame should be for a corresponding segment in
        `segments.data.to_delayed().ravel()`.
    segment_arr : da.Array
        Segmentation image with 3-dimensions: z, y ,yx

    Returns
    -------
    df_join : pd.DataFrame
        Index is a subset of the df_coords index that are found in segments.
        Column is the segment id the feature was found within.
    """
    assert segments.ndim == 3
    segments = da.asarray(segments)
    if not da.core._check_regular_chunks(segments.chunks):
        raise ValueError(
            "Irregular chunking not supported, please call `.rechunk(...)` first."
        )

    df_list = ddf_coords[["z", "y", "x"]].to_delayed()
    arr_list = segments.to_delayed().ravel()

    if len(df_list) != len(arr_list):
        raise ValueError(
            "Dask dataframe partitions are not aligned with number of dask array chunks"
        )

    results = []
    for frame, chunk in zip(df_list, arr_list):
        offsets = np.array(chunk.key[1:]) * np.array(segments.chunksize)
        result = dask.delayed(join_chunk)(frame, chunk, offsets)
        results.append(result)

    meta = dd.utils.make_meta(
        [("segment_id", np.int64)], index=pd.Index([], dtype=np.int64, name="feature")
    )
    return dd.from_delayed(results, meta=meta)


def join_chunk(frame, chunk, offsets):
    """Find the segment corresponding to each dataframe row.

    Parameters
    ----------
    frame: pd.DataFrame
        Locations of features in the global coordinates system, in columns
    chunk: np.ndarray
        Segmentation image.
    offsets:
        Offsets of this chunk in the global coordinate system.

    Returns
    -------
    df_join: pd.DataFrame
        index: frame.index
        columns: segment_id
    """
    if offsets.ndim != 1:
        raise ValueError("Offsets should be a 1-dim array")
    num_frame_columns = len(frame.columns)
    if num_frame_columns != chunk.ndim:
        raise ValueError(
            "Number of dataframe columns (%d) do not match the number of dimensions in the chunk (%d)"
            % (num_frame_columns, chunk.ndim)
        )
    if num_frame_columns != offsets.shape[0]:
        raise ValueError(
            "Number of dataframe columns (%d) do not matchin the size of offsets (%d)"
            % (num_frame_columns, offsets.shape[0])
        )

    frame -= offsets

    frame_min = frame.min()
    frame_max = frame.max()
    if (frame_min < 0).any() or (frame_max >= chunk.shape).any():
        msg = (
            "Frame and chunks are not coordinate aligned: offsets=%s chunk_shape=%s frame_shape=%s min=%s max=%s"
            % (offsets, chunk.shape, frame.shape, frame_min, frame_max)
        )
        raise ValueError(msg)

    points = frame.to_numpy().astype(np.int64)
    points = tuple(
        points.T.tolist()
    )  # format into a tuple of 3 arrays, for multi-dim fancy indexing.
    values = chunk[points]
    result = pd.DataFrame({"segment_id": values}, index=frame.index)
    result = result[result["segment_id"] != 0]
    return result
