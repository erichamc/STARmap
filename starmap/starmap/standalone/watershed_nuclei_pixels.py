import logging

import dask
import numpy as np

from skimage import io


def main():
    img = io.imread('/work/20190826OFC1_watershed_uint32.tiff')
    block_xy = 128

    result = []
    for y in range(0, img.shape[1], block_xy):
        for x in range(0, img.shape[2], block_xy):
            ymax = y + block_xy
            xmax = x + block_xy
            chunk = img[:, y:ymax, x:xmax]
            r = dask.delayed(get_chunk_pixel_lists)(chunk, y, x)
            result.append(r)
    logging.info('Number of chunks: %d', len(result))
    result = dask.delayed(concat_nonempty)(result).compute()
    np.save('result', result)
    #np.save('result_coords', result_coords)

def concat_nonempty(results):
    return np.concatenate([r for r in results if r is not None])

def get_chunk_pixel_lists(chunk, y, x):
    values = np.unique(chunk)
    result = []
    for value in values:

        if value == 0:
            continue

        nucleus = (chunk == value)
        coords = np.array(np.nonzero(nucleus))
        coords[1] += y
        coords[2] += x

        value_col = np.array([[value] * coords.shape[1]])
        y_col = np.array([[y] * coords.shape[1]])
        x_col = np.array([[x] * coords.shape[1]])
        data = np.transpose(np.vstack((y_col, x_col, value_col, coords)))
        result.append(data)

    result = np.vstack(result) if result else None
    #result_coords = np.vstack(result_coords) if result_coords else None
    return result#, result_coords


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    main()
