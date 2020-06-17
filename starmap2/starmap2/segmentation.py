"""Segments detected regions in an image."""
from cellpose import models
import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr


def segment(data, model_type, depth, gpu, net_avg=True, tile=True, cellprob_threshold=0.0, model_dir=None, **kwargs):
    """Use cellpose to segment nuclei in fluorescence data.

    Parameters
    ----------
    data : array of shape (z, y, x)
        Image used for detection of maxima and running watershed
    model_type : str
        "cyto" or "nuclei"
    depth : int or tuple of int with length 3
        Number of neighboring pixels to include when computaions on individual chunks
    gpu : bool
        Whether to use a GPU to do the computation (will not give back the memory!)
    net_avg: bool
        Whether to average 4 underlying models (more accurate) or just use a single model (faster)
    tile : bool
        Whether to rotate the image and average all the scores together (more accurate, but slower)
    cellprob_threshold : float
        all pixels with prob above threshold kept for masks

    Returns:
        segments : array of int64 with same shape as input
            Each segmented cell is assigned a number and all its pixels contain that value (0 is background)
    """
    data_arr = da.asarray(data)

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

    segments = segments.map_overlap(segment_merge_chunk,
                                    depth=depth,
                                    boundary=0,
                                    dtype=segments.dtype,
                                    orig_depth=depth)

    segments = da.overlap.trim_overlap(segments, depth, 'reflect')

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
    # Until templates are allowed in map_blocks, use this hack.
    # https://github.com/pydata/xarray/pull/3816
    if sum(chunk.shape) == 0:
        return chunk

    model = models.Cellpose(gpu=gpu, model_type=model_type, net_avg=net_avg, model_dir=model_dir)
    segments, _, _, _ = model.eval(chunk,
                                   channels=[0, 0],
                                   diameter=None,
                                   do_3D=True,
                                   net_avg=net_avg,
                                   tile=tile,
                                   cellprob_threshold=cellprob_threshold)

    orig_depth = da.overlap.coerce_depth(chunk.ndim, orig_depth)

    object_slices = ndimage.find_objects(segments)
    for label, oslice in enumerate(object_slices, 1):
        inside = True
        for dim in range(chunk.ndim):
            size = chunk.shape[dim]
            mid = (oslice[dim].start + oslice[dim].stop) // 2
            inside &= (mid > orig_depth[dim])
            inside &= (mid < size - orig_depth[dim])
        if not inside:
            segments[oslice] = np.where(segments[oslice] == label, 0, segments[oslice])

    # The upper 32 bits of the 64-bit segmentation space is reserved for identifying which chunk the
    # segmentation was done in.
    if segments.max() >= (1 << 32):  # Not likely to happen
        raise ValueError('Not allowed more than 2^32 features per chunk -- labels will overlap')

    if block_info is not None:
        num = block_info[None]['num-chunks']
        loc = block_info[None]['chunk-location']
        label_offset = np.ravel_multi_index(loc, num)
        if label_offset > 0:
            label_offset = label_offset << 32
            segments = np.where(segments > 0, segments + label_offset, 0)
    return segments


def segment_merge_chunk(chunk, orig_depth):
    orig_depth = da.overlap.coerce_depth(chunk.ndim, orig_depth)

    depth_all_zero = True
    for depth in orig_depth.values():
        if depth != 0:
            depth_all_zero = False
            break

    if depth_all_zero:
        return chunk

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


def constant_dilation(nucleus_labels, footprint, iterations=1):
    """Dilate a labelled nuclei image to determined the cell body.

    Parameters
    ----------
    nucleus_labels : n-d integer array
        Labelled regions of detected nuclei
    footprint : boolean-like of same dimension as `labels`
        Small patch denoting region to dilated a pixel during each round of dilation.
    iterations : int
        Number of rounds of dilation to apply to labels

    Returns
    -------
    cell_body_labels: array like `nucleus_labels`
        Cell-bodies labelled as areas around nuclei regions.
    """
    labels = da.asarray(nucleus_labels)
    depth = tuple(iterations * (np.array(footprint.shape) // 2))
    segments = labels.map_overlap(constant_dilation_chunk,
                                  footprint=footprint,
                                  iterations=iterations,
                                  depth=depth,
                                  dtype=labels.dtype)

    if isinstance(nucleus_labels, xr.DataArray):
        segments = xr.DataArray(segments,
                                dims=nucleus_labels.dims,
                                coords=nucleus_labels.coords,
                                name=nucleus_labels.name,
                                attrs=nucleus_labels.attrs)
        if 'processing' not in segments.attrs:
            segments.attrs['processing'] = []
        segments.attrs['processing'].append({
            'name': 'constant_dilation',
            'footprint': np.array(footprint).tolist(),
            'iterations': iterations
        })
    elif isinstance(nucleus_labels, np.ndarray):
        segments = segments.compute()
    return segments


def constant_dilation_chunk(labels, footprint, iterations):
    orig_mask = labels != 0

    dtype_max = np.iinfo(labels.dtype).max

    for _ in range(iterations):
        # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
        labels_max = ndimage.maximum_filter(labels, footprint=footprint)

        # Create a corresponding image where the minimum label "wins" in contested regions.
        labels_min = np.where(labels == 0, dtype_max, labels)  # Make all unlabelled (label=0) regions the maximum
        labels_min = ndimage.minimum_filter(labels_min, footprint=footprint)

        # Find regions where max & min agree.  This are where the regions between labels are correct.
        # If there is disagreement, go with the value from the original chunk OR the maximum label value wins.
        labels_fall_back = np.where(labels == 0, labels_max, labels)
        labels = np.where(labels_max == labels_min, labels_max, labels_fall_back)

    # Zero out the regions of the original labels (nuclei), leaving only the cell body.
    return np.where(orig_mask, 0, labels)
