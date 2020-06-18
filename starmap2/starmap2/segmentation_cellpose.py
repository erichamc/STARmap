"""Segments detected regions in an image use cellpose https://github.com/MouseLand/cellpose."""
import pathlib

import dask.array as da
import numpy as np
import xarray as xr

from starmap2 import segmentation_utils, utils


def segment_cellpose(data, model_type, gpu, net_avg, tile, cellprob_threshold, depth, model_dir, **unused_kwargs):
    """Use cellpose to segment nuclei in fluorescence data.

    Parameters
    ----------
    data : array of shape (z, y, x)
        Image used for detection of maxima and running watershed
    model_type : str
        "cyto" or "nuclei"
    gpu : bool
        Whether to use a GPU to do the computation (will not give back the memory!)
    net_avg: bool
        Whether to average 4 underlying models (more accurate) or just use a single model (faster)
    tile : bool
        Whether to rotate the image and average all the scores together (more accurate, but slower)
    cellprob_threshold : float
        Pixels with prob above threshold kept for masks.
    depth : int or tuple of int with length 3 or dictionary from dimension to int
        Number of neighboring pixels to include when computaions on individual chunks
    model_dir : str
        Optional location to download and cache cellpose models.  A value of None means ${HOME}/.cellpose/models

    Returns:
        segments : array of int64 with same shape as input
            Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """

    data_arr = da.asarray(data)

    depth = da.overlap.coerce_depth(data.ndim, depth)
    for dim in range(3):
        data_arr = utils.da_rechunk_for_depth(data_arr, dim, depth[dim])

    segments = data_arr.map_overlap(segment_chunk,
                                    depth=depth,
                                    boundary='reflect',
                                    trim=False,
                                    dtype=np.int64,
                                    model_type=model_type,
                                    gpu=gpu,
                                    net_avg=net_avg,
                                    tile=tile,
                                    cellprob_threshold=cellprob_threshold,
                                    model_dir=model_dir,
                                    orig_depth=depth)

    segments = segmentation_utils.merge_segments(segments, depth, boundary='reflect')

    if isinstance(data, xr.DataArray):
        segments = xr.DataArray(segments, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs)
        if 'processing' not in segments.attrs:
            segments.attrs['processing'] = []
        segments.attrs['processing'].append({
            'name': 'segment',
            'depth': depth,
            'gpu': gpu,
            'net_avg': net_avg,
            'tile': tile,
            'cellprob_threshold': cellprob_threshold
        })
    if isinstance(data, np.ndarray):
        segments = segments.compute()

    return segments


def segment_chunk(chunk, model_type, gpu, net_avg, tile, cellprob_threshold, model_dir, orig_depth, block_info=None):
    """Perform segmentation on an individual chunk.  See `segmentation_cellpose` above."""
    # Until templates are allowed in map_blocks, use this hack.
    # https://github.com/pydata/xarray/pull/3816
    if sum(chunk.shape) == 0:
        return chunk

    if isinstance(model_dir, str):
        model_dir = pathlib.Path(model_dir)

    # Import only when used.  Otherwise, it look for cuda immediately.
    from cellpose import models  # pylint: disable=import-outside-toplevel
    model = models.Cellpose(gpu=gpu, model_type=model_type, net_avg=net_avg, model_dir=model_dir)
    segments, _, _, _ = model.eval(chunk,
                                   channels=[0, 0],
                                   diameter=None,
                                   do_3D=True,
                                   net_avg=net_avg,
                                   tile=tile,
                                   cellprob_threshold=cellprob_threshold)

    # The upper 32 bits of the 64-bit segmentation space is reserved for identifying which chunk the
    # segmentation was done in.
    if segments.max() >= (1 << 32):  # Not likely to happen
        raise ValueError('Not allowed more than 2^32 features per chunk -- labels will overlap')

    segmentation_utils.remove_oob_and_offset(segments, orig_depth, block_info)  # Modifies in-place
    return segments
