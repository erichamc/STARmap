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
    ddf_coords : dask.DataFrame
        Feature coordinates in columns: z, y, x
    segments : da.Array
        Segmentation image with 3-dimensions: z, y ,yx

    The partitions of ddf_coords and segments should be in one to one correspondance,
    where the features in ddf_coords partition N should be within segments partition N.
    The ddf_coords coordinates should be in the global coordinate system.

    Returns
    -------
    df_join : pd.DataFrame
        Index is a subset of the df_coords index that are found in segments.
        Column is the segment id the feature was found within.
    """
    assert segments.ndim == 3
    segments = da.asarray(segments)

    # double the chunksize of segments in xy to match the ddf_coords chunksizes
    #chunksizes = segments.chunksize
    #segments = segments.rechunk({1: chunksizes[1]*2, 2: chunksizes[2]*2})

    if ddf_coords.npartitions != segments.npartitions:
        raise ValueError("Dask dataframe npartitions != dask array npartitions")

    df_list = ddf_coords[["z", "y", "x"]].partitions

    slices = da.core.slices_from_chunks(segments.chunks)
    chunks = segments.blocks.ravel()
    offsets = [np.array([c.start for c in aslice]) for aslice in slices]

    results = [
        dask.delayed(join_chunk)(df, chunk, offset)
        for df, chunk, offset in zip(df_list, chunks, offsets)
    ]

    meta = dd.utils.make_meta(
        [("segment_id", np.int64)], index=pd.Index([], dtype=np.int64, name="feature")
    )
    return dd.from_delayed(results, meta=meta)


def join_chunk(frame, chunk, offset):
    """Find the segment corresponding to each dataframe row.

    Parameters
    ----------
    frame: pd.DataFrame
        Locations of features in the global coordinates system, in columns
    chunk: np.ndarray
        Segmentation image.
    offset:
        Offsets of this chunk in the global coordinate system.

    Returns
    -------
    df_join: pd.DataFrame
        index: frame.index
        columns: segment_id
    """
    ncols = len(frame.columns)
    if ncols != chunk.ndim:
        raise ValueError("# df cols (%d) != chunk dims (%d)" % (ncols, chunk.ndim))
    if (ncols,) != offset.shape:
        raise ValueError("# df cols (%d) != offset shape (%s)" % (ncols, offset.shape))

    frame -= offset

    # Reassign edge values to any amplicons lying on the border
    frame.loc[frame.z>=chunk.shape[0],"z"] = chunk.shape[0]-1
    frame.loc[frame.y>=chunk.shape[1],"y"] = chunk.shape[1]-1
    frame.loc[frame.x>=chunk.shape[2],"x"] = chunk.shape[2]-1

    frame_min = frame.min().astype(np.int64)
    frame_max = frame.max().astype(np.int64)
    if (frame_min < 0).any() or (frame_max >= chunk.shape).any():
        msg = (
            "Frame and chunks are not aligned: offsets=%s chunk_shape=%s frame_shape=%s min=%s max=%s"
            % (offset, chunk.shape, frame.shape, frame_min, frame_max)
        )
        raise ValueError(msg)

    points = frame.to_numpy().astype(np.int64)

    # format into a tuple of 3 arrays, for multi-dim fancy indexing.
    points = tuple(points.T.tolist())
    values = chunk[points]
    result = pd.DataFrame({"segment_id": values}, index=frame.index)
    result = result[result["segment_id"] != 0]
    return result
