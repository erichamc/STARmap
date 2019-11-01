"""Module for performing watershed algorithm."""

import logging

import dask
import mahotas
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage
from skimage import color, draw, exposure, filters, morphology


def run(data, filter_size, smoothing_size, fill_radius, watershed_footprint):
    """Run a basic watershed to segment an image."""

    logging.info("""Running cell segmentation with parameters:
data.shape = %s
filter_size = %s
smoothing_size = %s
fill_radius = %s
watershed_footprint = %s""",
    data.shape, filter_size, smoothing_size, fill_radius, watershed_footprint)

    rescaled = exposure.rescale_intensity(data.astype(np.float))

    # Filter and threshold
    logging.info('Filtering')
    if isinstance(filter_size, np.ndarray) or filter_size:
        filtered = ndimage.median_filter(rescaled, size=filter_size)
    else:
        filtered = rescaled
    logging.info('Smoothing')
    if isinstance(smoothing_size, np.ndarray) or smoothing_size:
        smoothed = ndimage.gaussian_filter(filtered, sigma=smoothing_size)
    else:
        smoothed = filtered
    logging.info('Thresholding')
    threshold = filters.threshold_otsu(smoothed)
    thresholded = smoothed >= threshold

    # Fill holes
    logging.info('Fill holes')
    if fill_radius:
        fill_size = (4.0 / 3.0) * np.pi * (fill_radius ** 3)
        filled = morphology.remove_small_holes(thresholded, fill_size)
    else:
        filled = thresholded

    # Watershed
    logging.info('Watershed: distances')
    distances = mahotas.stretch(mahotas.distance(filled))
    if len(watershed_footprint) == 3:
        structure = np.ones(watershed_footprint)
    else:
        structure = np.ones((watershed_footprint, watershed_footprint, watershed_footprint))
    logging.info('Watershed: regmax')
    maxima = mahotas.morph.regmax(distances, Bc=structure)
    logging.info('Watershed: label')
    spots, unused_n_spots = mahotas.label(maxima, Bc=structure)
    surface = (distances.max() - distances)
    logging.info('Watershed: watershed')
    areas = mahotas.cwatershed(surface, spots)
    areas *= filled
    mask = areas > 0

    logging.info('Colorizing')
    cmap = plt.cm.get_cmap('jet')
    color_list = list(map(cmap, range(256)))
    np.random.shuffle(color_list)
    color_list[0] = (0, 0, 0, 1)  # Make value==0 black.
    colorized = color.label2rgb(areas, colors=color_list)

    return {
        'rescaled': rescaled,
        'filtered': filtered,
        'smoothed': smoothed,
        'thresholded': thresholded,
        'filled': filled,
        'areas': areas,
        'mask': mask,
        'colorized': colorized,
    }


def get_image_pixel_lists(img, block_xy, overlap, cell_dilation):
    """Return lists of pixels for each value present in img."""
    cellbody_selem = draw.ellipsoid(cell_dilation, cell_dilation, cell_dilation)[1:-1, 1:-1, 1:-1]

    # Divide image into overlapping set of chunks, and search each chunk in parallel using dask.
    result = []
    for y_offset in range(0, img.shape[1], block_xy):
        for x_offset in range(0, img.shape[2], block_xy):
            ymax = y_offset + block_xy + overlap
            xmax = x_offset + block_xy + overlap
            chunk = img[:, y_offset:ymax, x_offset:xmax]
            task = dask.delayed(get_chunk_pixel_lists)(chunk, y_offset, x_offset, block_xy,
                                                       cellbody_selem)
            result.append(task)
    logging.info('Number of chunks: %d', len(result))
    output = dask.delayed(concat_nonempty)(result)
    return output.compute()


def concat_nonempty(results):
    """Concatenate non-empty elements in input list."""
    return np.concatenate([r for r in results if r])


def get_chunk_pixel_lists(chunk, y_offset, x_offset, xy_max, selem):
    """Return lists of pixels for each value present in chunk."""

    def check_bounds(cell):
        """Reject object touching any of the boundaries, or whose extent starts inside the overlap.

        It is OK for an object to start 1 pixel inside the overlap, hence the "<= xy_max".  This is
        because we reject anything touching the top or left of this block at the zero-pixel.
        """
        arr = np.nonzero(cell)
        ymin = arr[1].min()
        xmin = arr[2].min()
        ymax = arr[1].max()
        xmax = arr[2].max()
        return ((0 < ymin <= xy_max) and (0 < xmin <= xy_max) and
                (ymax < chunk.shape[1] - 1) and (xmax < chunk.shape[2] - 1))

    # Allocate memory just once for us in every iteration of loop.
    out = np.zeros(chunk.shape, dtype=np.bool)

    values = np.unique(chunk)
    result = []
    for value in values:

        if value == 0:
            continue

        nucleus = (chunk == value)
        cell = morphology.binary_dilation(nucleus, selem=selem, out=out)
        if not check_bounds(cell):
            continue

        coords = np.nonzero(cell & ~nucleus)
        coords[1] += y_offset
        coords[2] += x_offset

        value_col = np.array([[value] * len(coords)])
        value_result = np.transpose((value_col,) + coords)
        result.append(value_result)
    if result:
        return np.stack(result)
    return None
