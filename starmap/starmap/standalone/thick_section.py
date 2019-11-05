import argparse
import logging
import os
import time

import dask
import dask.array as da
import mahotas
from matplotlib import colors
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage
from skimage import color
from skimage import exposure
from skimage import filters
from skimage import io
from skimage import morphology

from starmap.common import io_lib


def main():
    # TODO: Move this variable into parameters.
    # TODO: Save parameter file with output.
    # TODO: Include psf info in filename.
    #full_out_dir = os.path.join(out_dir, dataset)
    #os.makedirs(full_out_dir, exist_ok=True)

    logging.info('Reading')
    dapi = io.imread('/work/pipeline_thickl2vdeks7/2019-10-16_01.41.42_20190826OFC1_flip_stitched/RES(4552x2063x66)/CH_4/000000/000000_000000/000000_000000_000000.tif')
    logging.info('Initial shape %s', dapi.shape)# (66, 4552, 2063)
    logging.info('Initial dtype %s', dapi.dtype)

    arr = da.from_array(dapi, chunks=(66, 256, 256))
    result = arr.map_blocks(calc, dtype=np.uint32).compute()
    #io.imsave('/work/20190826OFC1_watershed_uint32.tiff', result)
    #io.imsave('/work/20190826OFC1_watershed_float32.tiff', result.astype(np.float32))



def calc(dapi, block_id=None):
    start = time.time()
    logging.info('Starting with block id %s of shape %s', block_id, dapi.shape)
    if dapi.shape == (0, 0, 0):
        return np.zeros(dapi.shape, dtype=np.uint32)

    filter_size = 3
    smoothing_size = 0
    fill_radius = 5
    watershed_footprint = 9

    logging.info('Rescaling %s', time.time() - start)
    rescaled = exposure.rescale_intensity(dapi.astype(np.float))

    # Filter and threshold
    logging.info('Filtering %s', time.time() - start)
    filtered = ndimage.median_filter(rescaled, size=filter_size) if filter_size else rescaled
    logging.info('Smoothing %s', time.time() - start)
    smoothed = ndimage.gaussian_filter(filtered, sigma=smoothing_size) if smoothing_size else filtered
    logging.info('Thresholding %s', time.time() - start)
    try:
        threshold = filters.threshold_otsu(smoothed)
    except:
        return np.zeros(dapi.shape, np.uint32)
    thresholded = smoothed >= threshold

    # Fill holes
    logging.info('Fill holes %s', time.time() - start)
    fill_size = (4.0 / 3.0) * np.pi * (fill_radius ** 3)
    filled = morphology.remove_small_holes(thresholded, fill_size)

    # Watershed
    logging.info('Watershed - distances %s', time.time() - start)
    distances = mahotas.stretch(mahotas.distance(filled))
    Bc = np.ones((watershed_footprint, watershed_footprint, watershed_footprint))
    logging.info('Watershed - regmax %s', time.time() - start)
    maxima = mahotas.morph.regmax(distances, Bc=Bc)
    logging.info('Watershed - label %s', time.time() - start)
    spots, unused_n_spots = mahotas.label(maxima, Bc=Bc)

    # logging.info('Writing spots %s', time.time() - start)
    #print(spots.dtype)
    #io.imsave('/work/20190826OFC1/20190826OFC1rnd0_ch4_spots.tiff', spots.astype(np.float32))

    surface = (distances.max() - distances)
    logging.info('Watershed - watershed %s', time.time() - start)
    areas = mahotas.cwatershed(surface, spots)
    areas *= filled
    logging.info('Done %s', time.time() - start)
    #print(areas.dtype)
    #io.imsave('/work/20190826OFC1/20190826OFC1rnd0_ch4_areas.tiff', areas.astype(np.float32))
    return areas



    # logging.info('output')

    # color_list = list(map(plt.cm.jet,range(0, 256, 1)))
    # np.random.seed(seed=23847623)
    # np.random.shuffle(color_list)
    # color_list[0] = (0., 0.,v0.,v1.)
    # colored = color.label2rgb(areas, colors=color_list)

    # result = np.stack([
    #         rescaled.astype(np.float32),
    #         filtered.astype(np.float32),
    #         smoothed.astype(np.float32),
    #         thresholded.astype(np.float32),
    #         filled.astype(np.float32),
    #         areas.astype(np.float32) / np.max(areas),
    #     ])

    # output = np.swapaxes(result, 0, 1)
    # prefix='/home/roat/thick'
    # io.imsave(f'{prefix}.tiff', output, imagej=True)
    # io.imsave(f'{prefix}_colored.tiff', (65535*colored).astype(np.int16))
    # logging.info('Done')

    # h5_file = f'{full_out_dir}/data_{fov}.h5'

    # df = registration.register_list([data_rnd[0] for data_rnd in data])
    # cf_manager = io_lib.CachedFile(h5_file, 'wb')
    # with cf_manager:
    #     local_fname = cf_manager.local_fname  # HACK
    #     df.to_hdf(local_fname, 'within_chn_reg', mode='w')



if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-4.4s %(thread)d %(filename)s:%(lineno)d %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    main()
