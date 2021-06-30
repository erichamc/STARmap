"""Segments detected regions in an image use cellpose https://github.com/MouseLand/cellpose."""
import gc
import logging

import dask.array as da
import numpy as np

from starmap import random_utils
from starmap.segmentation.segmentation_utils import (
    label_offset,
    merge_segments,
    remove_oob,
)

logger = logging.getLogger(__name__)


def segment_cell(
    cell,
    nucleus,
    diameter,
    filter_sigma=None,
    fast_mode=False,
):
    """Use cellpose to segment cells in 2-channel fluorescence data.

    Parameters
    ----------
    cell : array with dims: z, y, x
        Stain image for cell body detection
    nucleus : array with dims: z, y, x
        Stain image for nucleus detection
    diameter : tuple of size 3
        Approximate diameter (in pixels) of a segmented region, i.e. cell width
    filter_sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.


    Returns
    -------
    segments : array of int32 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    data = da.stack([cell, nucleus], axis=-1)
    # data = data.rechunk({-1: -1})  # cell/nucleus data is stacked together
    return segment(data, [1, 2], "cyto", diameter, filter_sigma, fast_mode)


def segment_nucleus(
    nucleus,
    model_type,
    diameter,
    filter_sigma=None,
    fast_mode=False,
):
    """Use cellpose to segment nucleus in single-channel fluorescence data.

    Parameters
    ----------
    nucleus : array with dims: z, y, x
        Stain image for nucleus detection
    model_type : "cyto" or "nuclei"
        Cellpose model to use
    diameter : tuple of size 3
        Approximate diameter (in pixels) of a segmented region, i.e. cell width
    filter_sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.

    Returns
    -------
    segments : array of int32 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    return segment(nucleus, [0, 0], model_type, diameter, filter_sigma, fast_mode)


def segment(
    data,
    channels,
    model_type,
    diameter,
    filter_sigma=None,
    fast_mode=False,
):
    """Use cellpose to segment nuclei in fluorescence data.

    Parameters
    ----------
    data : array of shape (z, y, x) or (z, y, x, channel)
        Image used for detection of maxima and running watershed
    channels : array of int with size 2
        See cellpose
    model_type : str
        "cyto" or "nuclei"
    diameter : tuple of size 3
        Approximate diameter (in pixels) of a segmented region, i.e. cell width
    filter_sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.


    Returns:
        segments : array of int32 with same shape as input
            Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    assert data.ndim in {3, 4}

    data = da.asarray(data)

    depth = np.array(diameter)
    if filter_sigma is not None:
        depth += filter_sigma
    depth = tuple(depth)

    if data.ndim == 3:
        depth_full = tuple(depth)
        drop_axis = None
    else:  # 4-d data includes a channel
        depth_full = tuple(depth) + (0,)  # No chunking in channel direction
        drop_axis = 3

    boundary = "reflect"

    # The `segment_chunk` function does not automatically trim the chunks, which is what trim=False now expects,
    # so chunks parameter is used to inform `map_overlap` to expect chunks larger by 2*depth.
    chunks = tuple(
        tuple(c + 2 * ddim for c in cdim) for cdim, ddim in zip(data.chunks, depth)
    )

    # TODO: Handle anistropy, instead of passing single number as diamter
    diameter_cellpose = diameter[1]

    segments = da.map_overlap(
        segment_chunk,
        data,
        depth=depth_full,
        boundary=boundary,
        trim=False,
        chunks=chunks,
        drop_axis=drop_axis,
        dtype=np.uint32,
        channels=channels,
        model_type=model_type,
        diameter=diameter_cellpose,
        filter_sigma=filter_sigma,
        fast_mode=fast_mode,
        orig_depth=depth,
    )

    depth_intermediate_trim = tuple(d // 2 for d in depth)
    depth_final_trim = tuple(
        d - d // 2 for d in depth
    )  # Same as depth_intermediate_trim except for odd depths

    segments = da.overlap.trim_overlap(
        segments, depth_intermediate_trim, boundary=boundary
    )
    return merge_segments(segments, depth_final_trim, boundary=boundary)


def segment_chunk(
    chunk,
    channels,
    model_type,
    diameter,
    filter_sigma,
    fast_mode,
    orig_depth,
    block_info=None,
):
    """Perform segmentation on an individual chunk.  See `segmentation_cellpose` above."""
    logger.info("Segmenting chunk")
    # Until templates are allowed in map_blocks, use this hack.
    if sum(chunk.shape) == 0:
        return np.zeros(chunk.shape, dtype=np.uint32)

    if filter_sigma is not None:
        import cupy as cp
        from cupyx.scipy import ndimage

        chunk_cp = cp.asarray(chunk)

        if chunk.ndim == 3:
            chunk_cp[:] = ndimage.gaussian_filter(chunk_cp, sigma=filter_sigma)
        else:  # 4d data has the cell/nucleus channel as the final dimension
            # Unfortunate that this is the last dimension, which makes this memory access
            # quite inefficient (accessing every-other element of array)
            assert chunk.shape[-1] == 2
            chunk_cp[..., 0] = ndimage.gaussian_filter(
                chunk_cp[..., 0], sigma=filter_sigma
            )
            chunk_cp[..., 1] = ndimage.gaussian_filter(
                chunk_cp[..., 1], sigma=filter_sigma
            )
        chunk = cp.asnumpy(chunk_cp)

    # Set random seed for reproducibility.
    import mxnet

    seed = random_utils.info2seed(block_info, "segmentation-mxnet")
    # mxnet random needs a single int (not uint32).  Combine the first 2 uint32 of the info2seed.
    mx_seed = (seed[0] << 32) + seed[1]
    mxnet.random.seed(mx_seed)

    seed = random_utils.info2seed(block_info, "segmentation-numpy")
    np.random.seed(seed)

    # Import only when used.  Otherwise, it look for cuda immediately, even on a non-cuda client
    # that is not running this library.
    from cellpose import models

    model = models.Cellpose(gpu=True, model_type=model_type, net_avg=not fast_mode)

    logger.info("Evaluating model")
    segments, _, _, _ = model.eval(
        chunk,
        batch_size=16,
        channels=channels,
        diameter=diameter,
        do_3D=True,
        net_avg=not fast_mode,
        augment=not fast_mode,
        tile=not fast_mode,
    )

    logger.info("Starting gc collect")
    gc.collect()

    logger.info("Updating bits")
    # Some bits are reserved for identifying which chunk the segmentation was done in.
    segments_max = segments.max()
    shift, offset = label_offset(block_info)
    allowed_segments = (1 << (31 - shift)) - 1
    if segments_max >= allowed_segments:
        raise ValueError(
            "Too many features in chunk; found %s, allowed %d"
            % (segments_max, allowed_segments)
        )

    segments = segments.astype(np.uint32)

    logger.info("Removing oob")

    remove_oob(segments, orig_depth)  # Modifies in-place
    segments <<= shift
    segments[segments > 0] += offset

    logger.info("Done segmenting chunk")
    return segments
