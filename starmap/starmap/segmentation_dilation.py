"""Segments detected regions in an image."""
import dask.array as da
import numpy as np
from scipy import ndimage
import xarray as xr

from starmap import utils


def segment_dilation_arr(nucleus_labels, footprint_nm, iterations=1):
    nucleus_labels = nucleus_labels.squeeze(['round', 'channel'])

    resolution_zyx = np.array(nucleus_labels.attrs['resolution'])
    footprint = np.ceil(footprint_nm / resolution_zyx).astype(int)
    footprint = utils.ellipsoid(*footprint)

    segments = segment_dilation(nucleus_labels.data, footprint, iterations)

    segments_arr = xr.DataArray(segments,
                                dims=nucleus_labels.dims,
                                coords=nucleus_labels.coords,
                                name=nucleus_labels.name,
                                attrs=nucleus_labels.attrs)

    segments_arr = segments_arr.expand_dims(['round', 'channel'])
    # TODO: Find a way to expand encoding along with channel
    for coord in {'encoding', 'display', 'fluorophore', 'kind'}:
        segments_arr.coords[coord] = ('channel', [segments_arr[coord].item()])

    return segments_arr


def segment_dilation(nucleus_labels, footprint, iterations=1):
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

    return labels
