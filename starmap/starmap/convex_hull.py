"""Utility for creating convex hulls of segmentation images."""
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.spatial import qhull
from skimage import segmentation


def find_hulls_arr(segments, diameter_um, footprint_nm, iterations):
    """Find the convex hulls of each labelled region in a segmentation image.

    Analyze parallel chunks of segments.

    Parameters
    ----------
    segments : n-d dask.Array
        Integer image with labelled regions
    diameter_um : float
        Size
    depth_extra : integer tuple of length segments.ndim
        Additional pixels in each direction to include in each parallel chunk.

    Returns
    -------
    hulls : dask.DataFrame
        Dataframe index is the segmentation label.  Each convex hull is stored as a
        array of n-d points in the `hull` column.
    """
    segments = segments.squeeze(["round", "channel"])
    resolution_zyx = np.array(segments.attrs["resolution"])
    footprint = iterations * (footprint_nm / resolution_zyx).astype(int)
    diameter = (1000 * diameter_um / resolution_zyx).astype(int)
    depth = tuple(footprint + diameter)
    return find_hulls(segments, depth)


def find_hulls(segments, depth):
    """Find the convex hulls of each labelled region in a segmentation image.

    Analyze parallel chunks of segments.

    Parameters
    ----------
    segments : n-d dask.Array
        Integer image with labelled regions
    depth : integer tuple of length segments.ndim
        Neighboring pixels in each direction to include in each parallel chunk.

    Returns
    -------
    hulls : dask.DataFrame
        Dataframe index is the segmentation label.  Each convex hull is stored as a
        array of n-d points in the `hull` column.
    """
    segments = da.asarray(segments)

    if not da.core._check_regular_chunks(
        segments.chunks
    ):  # pylint: disable=protected-access
        raise ValueError(
            "Irregular chunking not supported, please call `.rechunk(...)` first."
        )

    overlapping = da.overlap.overlap(segments, depth=depth, boundary=0)
    chunks = overlapping.to_delayed().ravel()

    results = []
    for chunk in chunks:
        chunk_offset = np.array(chunk.key[1:]) * np.array(segments.chunksize)
        result = dask.delayed(find_hulls_chunk)(chunk, depth, chunk_offset)
        results.append(result)
    df_meta = pd.DataFrame(
        columns=["hull"],
        index=pd.Index([], dtype=np.int64, name="hull_id"),
        dtype=object,
    )
    return dd.from_delayed(results, meta=df_meta)


def coerce(item, ndim):
    """Coerce item into np.array of size ndim.  If item is None, return array of zeros."""
    if item is None:
        item = np.zeros(ndim, dtype=np.int64)
    else:
        item = np.asarray(item)
        assert item.shape == (ndim,)
    return item


def find_hulls_chunk(segments, depth=None, chunk_offset=None):
    """Find convex hulls of regions in a single numpy array.

    Ignores hulls with midpoints in the border regions, which are pixels from neighboring chunks.
    Uses depth and chunk_offset to determine global coordinates for convex hull points.
    """
    chunk_offset = coerce(chunk_offset, segments.ndim)
    depth = coerce(depth, segments.ndim)

    # For efficiency, relabel starting from 1.
    segments_new, _, new2orig = segmentation.relabel_sequential(segments)

    index = []
    hulls = []
    objects = ndimage.find_objects(segments_new)

    maxes = [segments.shape[d] - depth[d] for d in range(segments.ndim)]

    for idx, obj in enumerate(objects):
        # Reject objects close to the borders of this overlapping chunk.
        if inside(obj, depth, maxes):
            bbox = segments_new[obj]  # Slice view.
            label_new = idx + 1  # Labels start at 1
            points = np.argwhere(bbox == label_new)
            hull = get_hull_points(points)
            if hull is not None:
                obj_offset = np.array([o.start for o in obj]) + chunk_offset - depth
                hull += obj_offset
                # PyArrow output does not support 2d numpy arrays as Series elements, so flatten to a list of arrays.
                # https://stackoverflow.com/questions/56266147/save-a-pandas-dataframe-with-a-column-with-2d-arrays-as-a-parquet-file-in-python
                hulls.append([p for p in hull])
                label_orig = new2orig[label_new]
                index.append(label_orig)

    return pd.DataFrame(
        {"hull": hulls}, index=pd.Index(index, name="hull_id"), dtype=object
    )


def get_hull_points(pnts):
    try:
        hull = qhull.ConvexHull(pnts)
    except qhull.QhullError:
        return None
    return hull.points[hull.vertices].astype(np.int32)


def inside(obj, mins, maxes):
    for obj_d, min_d, max_d in zip(obj, mins, maxes):
        mid_d = (obj_d.start + obj_d.stop) // 2
        if mid_d < min_d or mid_d >= max_d:
            return False
    return True
