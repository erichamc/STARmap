"""Methods common to segmentation algorithms."""
import logging

import dask.array as da
import numpy as np
from scipy import ndimage


def label_offset(block_info):
    if block_info is not None:
        num = block_info[None]['num-chunks']
        loc = block_info[None]['chunk-location']
        offset = np.ravel_multi_index(loc, num)
        if offset > 0:
            return offset << 32
    return 0


def remove_oob_and_offset(segments, depth, block_info=None):
    """In-place removal of objects near the edges of segmentation array."""
    offset = label_offset(block_info)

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
        value = label + offset if inside else 0
        segments[oslice][segments[oslice] == label] = value
    if missing_labels:
        logging.warning('Found %d missing labels for block_info=%s:\n%s', len(missing_labels), block_info,
                        missing_labels)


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
        orig_depth=depth)

    return da.overlap.trim_overlap(segments, depth, boundary)


def merge_segments_chunk(chunk, orig_depth):
    result = chunk.copy()

    for dim in range(chunk.ndim):
        depth = orig_depth[dim]
        if depth == 0:
            continue

        size = chunk.shape[dim]
        p23 = slice(2 * depth, 3 * depth)
        n23 = slice(size - 3 * depth, size - 2 * depth)

        if dim == 0:
            result[p23] = np.where(result[p23] == 0, chunk[:depth], result[p23])
            result[n23] = np.where(result[n23] == 0, chunk[-depth:], result[n23])
        elif dim == 1:
            result[:, p23] = np.where(result[:, p23] == 0, chunk[:, :depth], result[:, p23])
            result[:, n23] = np.where(result[:, n23] == 0, chunk[:, -depth:], result[:, n23])
        elif dim == 2:
            result[:, :, p23] = np.where(result[:, :, p23] == 0, chunk[:, :, :depth], result[:, :, p23])
            result[:, :, n23] = np.where(result[:, :, n23] == 0, chunk[:, :, -depth:], result[:, :, n23])
        else:
            raise NotImplementedError('Segmenting not implemented for >3 dimensions')

    return result
