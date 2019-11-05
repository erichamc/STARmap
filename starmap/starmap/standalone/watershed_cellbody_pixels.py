import argparse
import logging
import os

import dask
import numpy as np
from scipy import ndimage
from skimage import draw
from skimage import morphology

from skimage import io
from starmap.common import io_lib


def main():
    img = io.imread('/work/20190826OFC1_watershed_uint32.tiff')
    block_xy = 128
    overlap = 0
    cell_dilation = 4

    cellbody_selem = draw.ellipsoid(cell_dilation, cell_dilation, cell_dilation)[1:-1,1:-1,1:-1]
    pixel_lists = get_image_pixel_lists(img, block_xy, overlap, cellbody_selem)



def get_image_pixel_lists(img, block_xy, overlap, selem):
    result = []
    for y in range(0, img.shape[1], block_xy):
        for x in range(0, img.shape[2], block_xy):
            ymax = y + block_xy + overlap
            xmax = x + block_xy + overlap
            chunk = img[:, y:ymax, x:xmax]
            task = dask.delayed(get_chunk_pixel_lists)(chunk, y, x, block_xy, selem)
            result.append(task)
    logging.info(f'Number of chunks: {len(result)}')
    output = dask.delayed(concat_nonempty)(result)
    return output.compute()

def concat_nonempty(results):
    return np.concatenate([r for r in results if r])

def get_chunk_pixel_lists(chunk, y, x, xy_max, selem):
    def check_bounds(c):
        """Reject any object touching any of the boundaries, or whose extent starts inside the overlap.

        It is OK for an object to start 1 pixel inside the overlap, hence the "<= xy_max".  This is because
        we reject anything touching the top or left of this block at the zero-pixel.
        """
        arr = np.nonzero(c)
        ymin = arr[1].min()
        xmin = arr[2].min()
        ymax = arr[1].max()
        xmax = arr[2].max()
        return (0 < ymin <= xy_max) and (0 < xmin <= xy_max) and (ymax < chunk.shape[1] - 1) and (xmax < chunk.shape[2] - 1)

    out = np.zeros(chunk.shape, dtype=np.bool)  # Allocate memory just once for us in every iteration of loop.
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
        coords[1] += y
        coords[2] += x

        value_col = np.array([[value] * len(coords)])
        value_result = np.transpose((value_col,) + coords)
        result.append(value_result)
    if result:
        return np.stack(result)
    return None


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    main()
