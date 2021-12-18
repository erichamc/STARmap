"""Segments detected regions in an image."""
import dask.array as da
import numpy as np


def segment_dilation(labels, footprint, iterations=1):
    """Dilate a labelled image.

    Parameters
    ----------
    labels : n-d integer array
        Labelled regions of detected nuclei
    footprint : boolean-like of same dimension as `labels`
        Small patch denoting region to dilated a pixel during each round of dilation.
    iterations : int
        Number of rounds of dilation to apply to labels

    Returns
    -------
    dilated_labels: array like `labels`
    """
    labels = da.asarray(labels)
    footprint = np.asarray(footprint)
    depth = tuple(iterations * (np.array(footprint.shape) // 2))
    return labels.map_overlap(
        dilation_chunk,
        boundary="reflect",
        footprint=footprint,
        iterations=iterations,
        depth=depth,
        dtype=labels.dtype,
    )


def dilation_chunk(labels, footprint, iterations):
    if sum(labels.shape) == 0:
        return labels

    import cupy as cp
    from cupyx.scipy import ndimage

    labels = cp.asarray(labels)

    dtype_max = cp.iinfo(labels.dtype).max

    for i in range(iterations):
        # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
        labels_max = ndimage.maximum_filter(labels, footprint=footprint)

        # Create a corresponding image where the minimum label "wins" in contested regions.
        labels_min = np.where(
            labels == 0, dtype_max, labels
        )  # Make all unlabelled (label=0) regions the maximum
        labels_min = ndimage.minimum_filter(labels_min, footprint=footprint)

        # Find regions where max & min agree.  This are where the regions between labels are correct.
        # If there is disagreement, go with the value from the original chunk OR the maximum label value wins.
        labels_fall_back = cp.where(labels == 0, labels_max, labels)
        labels = cp.where(labels_max == labels_min, labels_max, labels_fall_back)

    return cp.asnumpy(labels)
