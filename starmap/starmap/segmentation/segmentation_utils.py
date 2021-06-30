"""Methods common to segmentation algorithms."""
import logging

import dask.array as da
import numpy as np
from scipy import ndimage

logger = logging.getLogger(__name__)


def label_offset(block_info):
    if block_info is not None:
        num = block_info[None]["num-chunks"]
        loc = block_info[None]["chunk-location"]
        shift = int(np.ceil(np.log2(np.prod(num))))
        offset = np.ravel_multi_index(loc, num)
        return shift, offset
    return 0, 0


def remove_oob(segments, depth):
    """In-place removal of objects near the edges of segmentation array."""
    depth = da.overlap.coerce_depth(segments.ndim, depth)
    maxes = [segments.shape[d] - depth[d] for d in range(segments.ndim)]

    object_slices = ndimage.find_objects(segments)
    missing_labels = []
    for label, oslice in enumerate(object_slices, 1):
        if oslice is None:
            missing_labels.append(label)
            continue
        inside = True
        for dim in range(segments.ndim):
            mid = (oslice[dim].start + oslice[dim].stop) // 2
            inside &= (mid >= depth[dim]) & (mid < maxes[dim])
        if not inside:
            segments[oslice][segments[oslice] == label] = 0
    if missing_labels:
        logger.warning(
            "Found %d missing labels:\n%s",
            len(missing_labels),
            missing_labels,
        )


def merge_segments(segments, depth, boundary):
    """Segments that extend into overlap regions have overlap data transferred to neighboring chunks.

    This algorithm does a map_overlap on a previous map_overlap(...trim=False), such that it can find
    segments from neighboring chunks.

    Parameters
    ----------
    segments : dask array
        Data that has been chunked, with an extra depth pixels around each chunks boundary.
    depth : int, tuple of ints, or dictionary from dim to int
        Depth of boundary to be trimmed off each chunk
    boundary : str or None
        Type of boundary condition used at image edges (all that really matters is if its None or not)

    Returns
    -------
    merged_segments : dask array with boundary w/depth removed
        Segments that bleed into overlap regions are resolved
    """
    depth = da.overlap.coerce_depth(segments.ndim, depth)

    depth_all_zero = np.array([d == 0 for d in depth.values()]).all()
    if depth_all_zero:
        return segments

    segments = segments.map_overlap(
        merge_segments_chunk,
        depth=depth,
        boundary=0,  # No segments outside of image
        dtype=segments.dtype,
        orig_depth=depth,
    )

    return da.overlap.trim_overlap(segments, depth, boundary)


def merge_segments_chunk(data, orig_depth):
    logger.info("Merging segments")
    if data.ndim > 3:
        raise NotImplementedError("Segment merging not implemented for >3 dimensions")

    out = data.copy()

    def slices(dim):
        depth = orig_depth[dim]
        size = data.shape[dim]
        p23 = slice(2 * depth, 3 * depth)
        n23 = slice(size - 3 * depth, size - 2 * depth)
        return depth, p23, n23

    for dim in range(data.ndim):
        depth, p23, n23 = slices(dim)
        if depth == 0:
            continue

        if dim == 0:
            out[p23] = np.where(out[p23] == 0, data[:depth], out[p23])
            out[n23] = np.where(out[n23] == 0, data[-depth:], out[n23])
        elif dim == 1:
            out[:, p23] = np.where(out[:, p23] == 0, data[:, :depth], out[:, p23])
            out[:, n23] = np.where(out[:, n23] == 0, data[:, -depth:], out[:, n23])
        elif dim == 2:
            out[:, :, p23] = np.where(
                out[:, :, p23] == 0, data[:, :, :depth], out[:, :, p23]
            )
            out[:, :, n23] = np.where(
                out[:, :, n23] == 0, data[:, :, -depth:], out[:, :, n23]
            )

    for dim_0 in range(data.ndim):
        depth_0, p23_0, n23_0 = slices(dim_0)
        if depth_0 == 0:
            continue

        for dim_1 in range(dim_0 + 1, data.ndim):
            depth_1, p23_1, n23_1 = slices(dim_1)
            if depth_1 == 0:
                continue

            if (dim_0, dim_1) == (0, 1):
                out[p23_0, p23_1] = np.where(
                    out[p23_0, p23_1] == 0, data[:depth_0, :depth_1], out[p23_0, p23_1]
                )
                out[p23_0, n23_1] = np.where(
                    out[p23_0, n23_1] == 0, data[:depth_0, -depth_1:], out[p23_0, n23_1]
                )
                out[n23_0, p23_1] = np.where(
                    out[n23_0, p23_1] == 0, data[-depth_0:, :depth_1], out[n23_0, p23_1]
                )
                out[n23_0, n23_1] = np.where(
                    out[n23_0, n23_1] == 0,
                    data[-depth_0:, -depth_1:],
                    out[n23_0, n23_1],
                )
            elif (dim_0, dim_1) == (0, 2):
                out[p23_0, :, p23_1] = np.where(
                    out[p23_0, :, p23_1] == 0,
                    data[:depth_0, :, :depth_1],
                    out[p23_0, :, p23_1],
                )
                out[p23_0, :, n23_1] = np.where(
                    out[p23_0, :, n23_1] == 0,
                    data[:depth_0, :, -depth_1:],
                    out[p23_0, :, n23_1],
                )
                out[n23_0, :, p23_1] = np.where(
                    out[n23_0, :, p23_1] == 0,
                    data[-depth_0:, :, :depth_1],
                    out[n23_0, :, p23_1],
                )
                out[n23_0, :, n23_1] = np.where(
                    out[n23_0, :, n23_1] == 0,
                    data[-depth_0:, :, -depth_1:],
                    out[n23_0, :, n23_1],
                )
            elif (dim_0, dim_1) == (1, 2):
                out[:, p23_0, p23_1] = np.where(
                    out[:, p23_0, p23_1] == 0,
                    data[:, :depth_0, :depth_1],
                    out[:, p23_0, p23_1],
                )
                out[:, p23_0, n23_1] = np.where(
                    out[:, p23_0, n23_1] == 0,
                    data[:, :depth_0, -depth_1:],
                    out[:, p23_0, n23_1],
                )
                out[:, n23_0, p23_1] = np.where(
                    out[:, n23_0, p23_1] == 0,
                    data[:, -depth_0:, :depth_1],
                    out[:, n23_0, p23_1],
                )
                out[:, n23_0, n23_1] = np.where(
                    out[:, n23_0, n23_1] == 0,
                    data[:, -depth_0:, -depth_1:],
                    out[:, n23_0, n23_1],
                )
    for dim_0 in range(data.ndim):
        depth_0, p23_0, n23_0 = slices(dim_0)
        if depth_0 == 0:
            continue

        for dim_1 in range(dim_0 + 1, data.ndim):
            depth_1, p23_1, n23_1 = slices(dim_1)
            if depth_1 == 0:
                continue
        for dim_2 in range(dim_1 + 1, data.ndim):
            depth_2, p23_2, n23_2 = slices(dim_2)
            if depth_2 == 0:
                continue

            assert (dim_0, dim_1, dim_2) == (0, 1, 2)

            out[p23_0, p23_1, p23_2] = np.where(
                out[p23_0, p23_1, p23_2] == 0,
                data[:depth_0, :depth_1, :depth_2],
                out[p23_0, p23_1, p23_2],
            )
            out[p23_0, p23_1, n23_2] = np.where(
                out[p23_0, p23_1, n23_2] == 0,
                data[:depth_0, :depth_1, -depth_2:],
                out[p23_0, p23_1, n23_2],
            )
            out[p23_0, n23_1, p23_2] = np.where(
                out[p23_0, n23_1, p23_2] == 0,
                data[:depth_0, -depth_1:, :depth_2],
                out[p23_0, n23_1, p23_2],
            )
            out[p23_0, n23_1, n23_2] = np.where(
                out[p23_0, n23_1, n23_2] == 0,
                data[:depth_0, -depth_1:, -depth_2:],
                out[p23_0, n23_1, n23_2],
            )
            out[n23_0, p23_1, p23_2] = np.where(
                out[n23_0, p23_1, p23_2] == 0,
                data[-depth_0:, :depth_1, :depth_2],
                out[n23_0, p23_1, p23_2],
            )
            out[n23_0, p23_1, n23_2] = np.where(
                out[n23_0, p23_1, n23_2] == 0,
                data[-depth_0:, :depth_1, -depth_2:],
                out[n23_0, p23_1, n23_2],
            )
            out[n23_0, n23_1, p23_2] = np.where(
                out[n23_0, n23_1, p23_2] == 0,
                data[-depth_0:, -depth_1:, :depth_2],
                out[n23_0, n23_1, p23_2],
            )
            out[n23_0, n23_1, n23_2] = np.where(
                out[n23_0, n23_1, n23_2] == 0,
                data[-depth_0:, -depth_1:, -depth_2:],
                out[n23_0, n23_1, n23_2],
            )

    logger.info("Done merging segments")
    return out
