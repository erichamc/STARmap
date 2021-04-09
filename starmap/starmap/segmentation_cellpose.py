"""Segments detected regions in an image use cellpose https://github.com/MouseLand/cellpose."""
import gc

import dask.array as da
import numpy as np
import xarray as xr

from starmap import random_utils
from starmap import segmentation_utils
from starmap import utils


def segment_cell_arr(cell_arr,
                     nucleus_arr,
                     diameter_um,
                     gpu,
                     net_avg,
                     tile,
                     cellprob_threshold,
                     augment,
                     filter_sigma_nm=None):
    """Use cellpose to segment cells in 2-channel fluorescence data.

    Parameters
    ----------
    cell_arr : xr.DataArray of shape (round, channel, z, y, x)
        Stain image for cell body detection
    nucleus_arr : xr.DataArray of shape (round, channel, z, y, x)
        Stain image for nucleus detection
    diameter_um : float
        Approximate diameter (in microns) of a segmented region, i.e. cell width
    gpu : bool
        Whether to use a GPU to do the computation (will not give back the memory!)
    net_avg: bool
        Whether to average 4 underlying models (more accurate) or just use a single model (faster)
    tile : bool
        Whether to rotate the image and average all the scores together (more accurate, but slower)
    cellprob_threshold : float
        Pixels with prob above threshold kept for masks.
    augment : bool
        Whether to augment by flipping and rotating tiles
    filter_sigma_nm : float
        Optional smoothing filter (in nanometers) applied prior to segmentation.


    Returns
    -------
    segments : array of int64 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    cell_arr_squeeze = cell_arr.squeeze(['round', 'channel'])
    nucleus_arr_squeeze = nucleus_arr.squeeze(['round', 'channel'])

    resolution_zyx = np.array(cell_arr_squeeze.attrs['resolution'])
    diameter = int(1000 * diameter_um / resolution_zyx[1])  # TODO: Handle anisotropy
    depth = tuple((1000 * diameter_um / resolution_zyx).astype(int))

    filter_sigma = None
    if filter_sigma_nm is not None:
        filter_sigma = tuple(filter_sigma_nm / np.array(resolution_zyx))

    data = da.stack([cell_arr_squeeze.data, nucleus_arr_squeeze.data], axis=-1)
    data = data.rechunk({-1: -1})

    segments = segment(data, [1, 2], 'cyto', diameter, gpu, net_avg, tile, cellprob_threshold, augment, depth,
                       filter_sigma)

    segments_arr = xr.DataArray(segments,
                                dims=cell_arr_squeeze.dims,
                                coords=cell_arr_squeeze.coords,
                                name=cell_arr_squeeze.name,
                                attrs=cell_arr_squeeze.attrs)

    segments_arr = segments_arr.expand_dims(['round', 'channel'])
    # TODO: Find a way to expand encoding along with channel
    for coord in {'encoding', 'display', 'fluorophore', 'kind'}:
        if coord in segments_arr.coords:
            segments_arr.coords[coord] = ('channel', [segments_arr[coord].compute().item()])

    return segments_arr


def segment_nucleus_arr(nucleus_arr,
                        model_type,
                        diameter_um,
                        gpu,
                        net_avg,
                        tile,
                        cellprob_threshold,
                        augment,
                        filter_sigma_nm=None):
    """Use cellpose to segment nucleus in single-channel fluorescence data.

    Parameters
    ----------
    nucleus_arr : xr.DataArray of shape (round, channel, z, y, x)
        Stain image for nucleus detection
    diameter_um : float
        Approximate diameter (in microns) of a segmented region, i.e. cell width
    gpu : bool
        Whether to use a GPU to do the computation (will not give back the memory!)
    net_avg: bool
        Whether to average 4 underlying models (more accurate) or just use a single model (faster)
    tile : bool
        Whether to rotate the image and average all the scores together (more accurate, but slower)
    cellprob_threshold : float
        Pixels with prob above threshold kept for masks.
    augment : bool
        Whether to augment by flipping and rotating tiles
    filter_sigma_nm : float
        Optional smoothing filter (in nanometers) applied prior to segmentation.


    Returns
    -------
    segments : array of int64 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    nucleus_arr_squeeze = nucleus_arr.squeeze(['round', 'channel'])

    resolution_zyx = np.array(nucleus_arr_squeeze.attrs['resolution'])
    diameter = int(1000 * diameter_um / resolution_zyx[1])  # TODO: Handle anisotropy
    depth = tuple((1000 * diameter_um / resolution_zyx).astype(int))

    filter_sigma = None
    if filter_sigma_nm is not None:
        filter_sigma = tuple(filter_sigma_nm / np.array(resolution_zyx))

    segments = segment(nucleus_arr_squeeze.data, [0, 0], model_type, diameter, gpu, net_avg, tile, cellprob_threshold,
                       augment, depth, filter_sigma)

    segments_arr = xr.DataArray(segments,
                                dims=nucleus_arr_squeeze.dims,
                                coords=nucleus_arr_squeeze.coords,
                                name=nucleus_arr_squeeze.name,
                                attrs=nucleus_arr_squeeze.attrs)

    segments_arr = segments_arr.expand_dims(['round', 'channel'])
    # TODO: Find a way to expand encoding along with channel
    for coord in {'encoding', 'display', 'fluorophore', 'kind'}:
        if coord in segments_arr.coords:
            segments_arr.coords[coord] = ('channel', [segments_arr[coord].compute().item()])

    return segments_arr


def segment(data,
            channels,
            model_type,
            diameter,
            gpu,
            net_avg,
            tile,
            cellprob_threshold,
            augment,
            depth,
            filter_sigma=None):
    """Use cellpose to segment nuclei in fluorescence data.

    Parameters
    ----------
    data : array of shape (z, y, x) or (z, y, x, channel)
        Image used for detection of maxima and running watershed
    channels : array or int with size 2
        See cellpose
    model_type : str
        "cyto" or "nuclei"
    diameter : int
        Approximate diameter (in pixels) of a segmented region, i.e. cell width
    gpu : bool
        Whether to use a GPU to do the computation (will not give back the memory!)
    net_avg: bool
        Whether to average 4 underlying models (more accurate) or just use a single model (faster)
    tile : bool
        Whether to rotate the image and average all the scores together (more accurate, but slower)
    cellprob_threshold : float
        Pixels with prob above threshold kept for masks.
    augment : bool
        Whether to augment by flipping and rotating tiles
    depth : tuple of int
        Overlap pixels for chunked computation, one for each spatial direction.
    filter_sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.


    Returns:
        segments : array of int64 with same shape as input
            Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    assert data.ndim in {3, 4}
    depth_ndim = len(depth)
    assert depth_ndim == 3

    data = da.asarray(data)

    if data.ndim == 3:
        depth_full = depth
        drop_axis = None
    else:  # 4-d data includes a channel
        depth_full = tuple(depth) + (0, )  # No chunking in channel direction
        drop_axis = 3

    boundary = 'reflect'

    # The `segment_chunk` function does not automatically trim the chunks, which is what trim=False now expects,
    # so chunks parameter is used to inform `map_overlap` to expect chunks larger by 2*depth.
    chunks = tuple(tuple(c + 2 * ddim for c in cdim) for cdim, ddim in zip(data.chunks, depth))

    segments = utils.map_overlap_wait(segment_chunk,
                                      data,
                                      depth=depth_full,
                                      boundary=boundary,
                                      trim=False,
                                      chunks=chunks,
                                      drop_axis=drop_axis,
                                      dtype=np.int64,
                                      channels=channels,
                                      model_type=model_type,
                                      diameter=diameter,
                                      gpu=gpu,
                                      net_avg=net_avg,
                                      tile=tile,
                                      cellprob_threshold=cellprob_threshold,
                                      augment=augment,
                                      filter_sigma=filter_sigma,
                                      orig_depth=depth)

    depth_intermediate_trim = tuple(d // 2 for d in depth)
    depth_final_trim = tuple(d - d // 2 for d in depth)  # Same as depth_intermediate_trim except for odd depths

    segments = da.overlap.trim_overlap(segments, depth_intermediate_trim, boundary=boundary)
    return segmentation_utils.merge_segments(segments, depth_final_trim, boundary=boundary)


def segment_chunk(chunk,
                  channels,
                  model_type,
                  diameter,
                  gpu,
                  net_avg,
                  tile,
                  cellprob_threshold,
                  augment,
                  filter_sigma,
                  orig_depth,
                  block_info=None):
    """Perform segmentation on an individual chunk.  See `segmentation_cellpose` above."""
    # Until templates are allowed in map_blocks, use this hack.
    # https://github.com/pydata/xarray/pull/3816
    if sum(chunk.shape) == 0:
        return np.zeros(chunk.shape, dtype=np.int64)

    if filter_sigma is not None:
        import cupy as cp
        from cupyimg.scipy import ndimage
        chunk_cp = cp.asarray(chunk)

        if chunk.ndim == 3:
            chunk_cp = ndimage.gaussian_filter(chunk_cp, sigma=filter_sigma)
        else:  # 4d data has the cell/nucleus channel as the final dimension
            assert chunk.shape[-1] == 2
            chunk0_cp = ndimage.gaussian_filter(chunk_cp[..., 0], sigma=filter_sigma)
            chunk1_cp = ndimage.gaussian_filter(chunk_cp[..., 1], sigma=filter_sigma)
            chunk_cp = cp.stack([chunk0_cp, chunk1_cp], axis=-1)
        chunk = cp.asnumpy(chunk_cp)

    # Set random seed for reproducibility.
    import mxnet
    seed = random_utils.info2seed(block_info, 'segmentation-mxnet')
    # mxnet random needs a single int (not uint32).  Combine the first 2 uint32 of the info2seed.
    mx_seed = (seed[0] << 32) + seed[1]
    mxnet.random.seed(mx_seed)

    seed = random_utils.info2seed(block_info, 'segmentation-numpy')
    np.random.seed(seed)

    # Import only when used.  Otherwise, it look for cuda immediately, even on a non-cuda client
    # that is not running this library.
    from cellpose import models
    model = models.Cellpose(gpu=gpu, model_type=model_type, net_avg=net_avg)

    segments, _, _, _ = model.eval(chunk,
                                   batch_size=16,
                                   channels=channels,
                                   diameter=diameter,
                                   do_3D=True,
                                   net_avg=net_avg,
                                   augment=augment,
                                   tile=tile,
                                   cellprob_threshold=cellprob_threshold)

    # Cellpose leaves a lot of garbage to be collected.
    gc.collect()

    # The upper 32 bits of the 64-bit segmentation space is reserved for identifying which chunk the
    # segmentation was done in.
    if segments.max() >= (1 << 32):  # Not likely to happen
        raise ValueError('Not allowed more than 2^32 features per chunk -- labels will overlap')

    segmentation_utils.remove_oob_and_offset(segments, orig_depth, block_info)  # Modifies in-place
    return segments
