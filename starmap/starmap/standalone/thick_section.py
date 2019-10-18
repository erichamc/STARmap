import argparse
import logging
import os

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

    raw_file_list = ['/mnt/ssd/data/raw/20190716_ofc36_thinsection/20190716_ofc36_thinsection_flip_StitchedImage.ims']
    data = io_lib.read_raw_ims(raw_file_list)
    dapi = data[0][0]

    filter_size = 3
    smoothing_size = 0
    fill_radius = 5
    watershed_footprint = 9

    rescaled = exposure.rescale_intensity(dapi.astype(np.float))

    # Filter and threshold
    logging.info('Filtering')
    filtered = ndimage.median_filter(rescaled, size=filter_size) if filter_size else rescaled
    logging.info('Smoothing')
    smoothed = ndimage.gaussian_filter(filtered, sigma=smoothing_size) if smoothing_size else filtered
    logging.info('Thresholding')
    threshold = filters.threshold_otsu(smoothed)
    thresholded = smoothed >= threshold

    # Fill holes
    logging.info('Fill holes')
    fill_size = (4.0 / 3.0) * np.pi * (fill_radius ** 3)
    filled = morphology.remove_small_holes(thresholded, fill_size)

    # Watershed
    logging.info('Watershed - distances')
    distances = mahotas.stretch(mahotas.distance(filled))
    Bc = np.ones((watershed_footprint, watershed_footprint, watershed_footprint))
    logging.info('Watershed - regmax')
    maxima = mahotas.morph.regmax(distances, Bc=Bc)
    logging.info('Watershed - label')
    spots, unused_n_spots = mahotas.label(maxima, Bc=Bc)
    surface = (distances.max() - distances)
    logging.info('Watershed - watershed')
    areas = mahotas.cwatershed(surface, spots)
    areas *= filled

    logging.info('output')

    color_list = list(map(plt.cm.jet,range(0, 256, 1)))
    np.random.seed(seed=23847623)
    np.random.shuffle(color_list)
    color_list[0] = (0.,0.,0.,1.)
    colored = color.label2rgb(areas, colors=color_list)

    result = np.stack([
            rescaled.astype(np.float32),
            filtered.astype(np.float32),
            smoothed.astype(np.float32),
            thresholded.astype(np.float32),
            filled.astype(np.float32),
            areas.astype(np.float32) / np.max(areas),
        ])

    output = np.swapaxes(result, 0, 1)
    prefix='/home/roat/thick'
    io.imsave(f'{prefix}.tiff', output, imagej=True)
    io.imsave(f'{prefix}_colored.tiff', (65535*colored).astype(np.int16))
    logging.info('Done')

    # h5_file = f'{full_out_dir}/data_{fov}.h5'

    # df = registration.register_list([data_rnd[0] for data_rnd in data])
    # cf_manager = io_lib.CachedFile(h5_file, 'wb')
    # with cf_manager:
    #     local_fname = cf_manager.local_fname  # HACK
    #     df.to_hdf(local_fname, 'within_chn_reg', mode='w')



if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    main()
