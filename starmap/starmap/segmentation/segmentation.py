"""Segments detected regions in an image use cellpose https://github.com/MouseLand/cellpose."""
import logging
import os

import dask
import dask.array as da
import numpy as np

from starmap.segmentation import segmentation_utils

logger = logging.getLogger(__name__)

if "CELLPOSE_LOCAL_MODELS_PATH" not in os.environ:
    dir_path = os.path.dirname(os.path.realpath(__file__))
    os.environ["CELLPOSE_LOCAL_MODELS_PATH"] = os.path.join(dir_path, "cellpose_models")


class SegmentationError(Exception):
    """Error in image segmentation."""


def segment_cell(
    cell,
    nucleus,
    diameter,
    sigma=None,
    fast_mode=False,
    use_anisotropy=False,
    iou_depth=2,
    iou_threshold=0.7,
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
    sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.
    use_anisotropy : bool
        If true, use anisotropy parameter of cellpose
    iou_depth: dask depth parameter
        Number of pixels of overlap to use in intersection-over-union calculation when
        linking segments across neighboring dask chunks.
    iou_threshold: float
        Minimum intersection-over-union in neighboring dask chunks to be considered
        the same segment.  The region for calculating IOU is given by the iou_depth
        parameter.

    Returns
    -------
    segments : array of int32 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    data = da.stack([cell, nucleus], axis=-1)
    return segment(
        data,
        [1, 2],
        "cyto",
        diameter,
        sigma,
        fast_mode,
        use_anisotropy,
        iou_depth,
        iou_threshold,
    )


def segment_nucleus(
    nucleus,
    model_type,
    diameter,
    sigma=None,
    fast_mode=False,
    use_anisotropy=False,
    iou_depth=2,
    iou_threshold=0.7,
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
    sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.
    use_anisotropy : bool
        If true, use anisotropy parameter of cellpose
    iou_depth: dask depth parameter
        Number of pixels of overlap to use in intersection-over-union calculation when
        linking segments across neighboring dask chunks.
    iou_threshold: float
        Minimum intersection-over-union in neighboring dask chunks to be considered
        the same segment.  The region for calculating IOU is given by the iou_depth
        parameter.

    Returns
    -------
    segments : array of int32 with same shape as input
        Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    data = da.stack([nucleus], axis=-1)
    return segment(
        data,
        [0, 0],
        model_type,
        diameter,
        sigma,
        fast_mode,
        use_anisotropy,
        iou_depth,
        iou_threshold,
    )


def segment(
    image,
    channels,
    model_type,
    diameter,
    sigma=None,
    fast_mode=False,
    use_anisotropy=False,
    iou_depth=2,
    iou_threshold=0.7,
):
    """Use cellpose to segment nuclei in fluorescence data.

    Parameters
    ----------
    image : array of shape (z, y, x, channel)
        Image used for detection of objects
    channels : array of int with size 2
        See cellpose
    model_type : str
        "cyto" or "nuclei"
    diameter : tuple of size 3
        Approximate diameter (in pixels) of a segmented region, i.e. cell width
    sigma: tuple of size 3
        Optional smoothing filter applied prior to segmentation.
    fast_mode : bool
        In fast mode, network averaging, tiling, and augmentation are turned off.
    use_anisotropy : bool
        If true, use anisotropy parameter of cellpose
    iou_depth: dask depth parameter
        Number of pixels of overlap to use in intersection-over-union calculation when
        linking segments across neighboring dask chunks.
    iou_threshold: float
        Minimum intersection-over-union in neighboring dask chunks to be considered
        the same segment.  The region for calculating IOU is given by the iou_depth
        parameter.

    Returns:
        segments : array of int32 with same shape as input
            Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    assert image.ndim == 4, image.ndim
    assert image.shape[-1] in {1, 2}, image.shape
    assert diameter[1] == diameter[2], diameter

    diameter_yx = diameter[1]
    anisotropy = diameter[0] / diameter[1] if use_anisotropy else None

    image = da.asarray(image)
    chunksizes = image.chunksize
    image = image.rechunk({-1: -1})  # color channel is chunked together

    depth = np.array(diameter, dtype=np.float64)
    if sigma is not None:
        depth += sigma

    depth = tuple(np.ceil(depth).astype(np.int64))

    boundary = "reflect"

    # No chunking in channel direction
    image = da.overlap.overlap(image, depth + (0,), boundary)
    blocks = image.blocks.ravel()
    block_iter = zip(np.ndindex(*image.numblocks), blocks)

    labeled_blocks = np.empty(image.numblocks[:-1], dtype=object)
    total = None
    for index, input_block in block_iter:
        # Note that the chunks returned by segment_chunk have an extra border of 1
        # pixel in each dimension (on the high end) used for linking them together.
        labeled_block, n = dask.delayed(segment_chunk, nout=2)(
            input_block,
            channels,
            model_type,
            diameter_yx,
            anisotropy,
            sigma,
            fast_mode,
            index,
        )

        shape = input_block.shape[:-1]
        labeled_block = da.from_delayed(labeled_block, shape=shape, dtype=np.int32)

        n = dask.delayed(np.int32)(n)
        n = da.from_delayed(n, shape=(), dtype=np.int32)

        total = n if total is None else total + n

        block_label_offset = da.where(labeled_block > 0, total, np.int32(0))
        labeled_block += block_label_offset

        labeled_blocks[index[:-1]] = labeled_block
        total += n

    # Put all the blocks together
    block_labeled = da.block(labeled_blocks.tolist())

    depth = da.overlap.coerce_depth(len(depth), depth)

    if np.prod(block_labeled.numblocks) > 1:
        iou_depth = da.overlap.coerce_depth(len(depth), iou_depth)

        if any(iou_depth[ax] > depth[ax] for ax in depth.keys()):
            raise SegmentationError("iou_depth (%s) > depth (%s)" % (iou_depth, depth))

        trim_depth = {k: depth[k] - iou_depth[k] for k in depth.keys()}
        block_labeled = da.overlap.trim_internal(
            block_labeled, trim_depth, boundary=boundary
        )
        block_labeled = segmentation_utils.link_labels(
            block_labeled,
            total,
            iou_depth,
            iou_threshold=iou_threshold,
        )

        block_labeled = da.overlap.trim_internal(
            block_labeled, iou_depth, boundary=boundary
        )

    else:
        block_labeled = da.overlap.trim_internal(
            block_labeled, depth, boundary=boundary
        )

    return block_labeled


def segment_chunk(
    chunk,
    channels,
    model_type,
    diameter_yx,
    anisotropy,
    sigma,
    fast_mode,
    index,
):
    """Perform segmentation on an individual chunk.

    Note that the depth is mostly trimmed off (except for 1 pixel) within this function,
    rather than left to the client.  This helps keep the client's dask task graph smaller.
    """
    if sigma is not None:
        import cupy as cp
        from cupyx.scipy import ndimage

        # 4d data has the cell/nucleus channel as the final dimension
        # Unfortunate that this is the last dimension, which makes this memory access
        # quite inefficient (accessing every-other element of array)
        chunk_cp = cp.asarray(chunk)
        chunk_cp[..., 0] = ndimage.gaussian_filter(chunk_cp[..., 0], sigma=sigma)
        if chunk_cp.shape[-1] > 1:
            chunk_cp[..., 1] = ndimage.gaussian_filter(chunk_cp[..., 1], sigma=sigma)
        chunk = cp.asnumpy(chunk_cp)

    # Cellpose seems to have some randomness, which is made deterministic by using the block
    # details as a random seed.
    np.random.seed(index)

    from cellpose import models

    model = models.CellposeModel(gpu=True, model_type=model_type, net_avg=not fast_mode)

    logger.info("Evaluating model")
    segments, _, _, = model.eval(
        chunk,
        batch_size=4,
        channels=channels,
        z_axis=0,
        channel_axis=3,
        diameter=diameter_yx,
        do_3D=False,
        stitch_threshold=0.25,
        anisotropy=anisotropy,
        net_avg=not fast_mode,
        augment=not fast_mode,
        tile=not fast_mode,
    )
    logger.info("Done segmenting chunk")

    return segments.astype(np.int32), segments.max()


def copy_morph(
    fovs,
    fov_len,
    morph_signal_paths,
    path_dapi,
    path_rna,
    dapi_chn,
    rna_chn,
    shape
):
    tasks = []
    for i, fov in enumerate(fovs):
        tasks.append(
            dask.delayed(copy_morph_fov)(
                fov,
                fov_len,
                morph_signal_paths[i],
                path_dapi,
                path_rna,
                dapi_chn,
                rna_chn,
                shape
            )
        )
    return tasks

def copy_morph_fov(
    fov,
    fov_len,
    morph_path,
    path_dapi,
    path_rna,
    dapi_chn,
    rna_chn,
    shape
):
    from starmap.utils import io_lib, os_lib, utils_lib
    from starmap import storage

    cyto_fn = os_lib.join(path_rna, f"CH_{rna_chn}", f"F{fov.zfill(fov_len)}.tif")
    dapi_fn = os_lib.join(path_dapi, f"CH_{dapi_chn}", f"F{fov.zfill(fov_len)}.tif")
    morph_im = np.stack([io_lib.read_tiff(cyto_fn), io_lib.read_tiff(dapi_fn)], axis=-1)
    morph_im = da.from_array(morph_im, chunks=[96, shape[1]//2, shape[2]//2, -1])
    task = storage.write_array(morph_im, morph_path, overwrite=True)
    (task,) = utils_lib.compute(task, scheduler='synchronous')
    return task


def label_fovs(
    fovs,
    morph_paths,
    fov_cyto_seg_path,
    diameter_um,
    fast_mode
):
    tasks = []
    for i, _ in enumerate(fovs):
        tasks.append(
            dask.delayed(label_fov)(
                morph_paths[i],
                fov_cyto_seg_path[i],
                diameter_um,
                fast_mode,
            )
        )
    return tasks

def label_fov(
    morph_path,
    fov_cyto_seg_path,
    diameter_um,
    fast_mode
):

    #from starmap.utils import io_lib, os_lib, utils_lib
    from starmap import storage
    morph_im = storage.read_array(morph_path)
    labels = segment(
                morph_im,
                [1,2],
                'custom_20230201',
                diameter_um,
                sigma=None,
                fast_mode=fast_mode,
                use_anisotropy=True,
                iou_depth=2,
                iou_threshold=0.7,
            )

    from starmap.utils import utils_lib
    #(labels,) = utils_lib.compute(labels, scheduler='synchronous')
    out = storage.write_array(labels, fov_cyto_seg_path, overwrite=True)
    #out = storage.write_array(da.from_array(labels, chunks=[64, shape[1]//4, shape[2]//4]), fov_cyto_seg_path, overwrite=True)
    return utils_lib.compute(out)

def hull_fovs(
    fovs,
    fov_cyto_seg_path,
    fov_hulls_path,
    max_ns
):
    tasks = []
    for i, _ in enumerate(fovs):
        tasks.append(
            dask.delayed(hull_fov)(
                fov_cyto_seg_path[i],
                fov_hulls_path[i],
                max_ns[i]
            )
        )
    return tasks

def hull_fov(
    fov_cyto_seg_path,
    fov_hulls_path,
    max_n
):
    from starmap import storage
    from starmap.segmentation import convex_hull
    from starmap.utils import utils_lib
    labels = storage.read_array(fov_cyto_seg_path)
    depth = tuple(128*np.ones_like(labels.shape))
    depth[0] = min(labels.shape[0], 128)
    hulls = convex_hull.find_hulls(labels, depth)
    (hulls,) = utils_lib.compute(hulls)
    hulls.index += max_n
    hulls.to_parquet(fov_hulls_path, engine='pyarrow')
    #task = storage.write_df(hulls, fov_hulls_path, overwrite=True)
    return None


def center_of_mass_fovs(
    fovs,
    fov_cyto_seg_path,
    fov_com_path
):
    max_n = []
    for i, _ in enumerate(fovs):
        max_n.append(
            dask.delayed(center_of_mass_fov)(
                fov_cyto_seg_path[i],
                fov_com_path[i]
            )
        )
    return max_n

def center_of_mass_fov(
    fov_cyto_seg_path,
    fov_com_path
):
    from starmap import storage
    from starmap.utils import utils_lib
    from starmap.quantification import segment_quantification
    
    labels = storage.read_array(fov_cyto_seg_path)
    df_com = segment_quantification.quantify_com_seg(labels)
    (df_com,) = utils_lib.compute(df_com)
    df_com.to_parquet(fov_com_path, engine='pyarrow')
    #(df_com, out) = utils_lib.compute(df_com, out, scheduler='synchronous')
    if df_com.shape[0] == 0:
        df_com_max = 0
    else:
        df_com_max = df_com.index.values.max()
    return df_com_max