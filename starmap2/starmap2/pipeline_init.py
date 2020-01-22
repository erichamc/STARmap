import logging

import dask.array as da
import numpy as np

from starmap2 import deconvolve
from starmap2 import raw_data
from starmap2 import storage
from starmap2 import stitch


def run(data_dir,
        dataset,
        round_names_dct,
        stitch_channels_dct,
        stitch_overlap=60,
        stitch_min_match=2,
        deconv_rounds=None,
        deconv_iters=20,
        deconv_xy_size=256,
        deconv_xy_num=4,
        viz_downsamples=2,
        skip_cv=False,
        zarr_tile_size=1024):

    logging.info('Reading raw')
    data_dct, resolution = raw_data.read_stack(data_dir, dataset, round_names_dct)

    def store2(data, viz, stage):
        tasks_zarr = storage.write_dataset_zarr(data, data_dir, dataset, stage)
        if skip_cv:
            return tasks_zarr, None
        tasks_cv = storage.write_dataset_cv(viz, resolution, data_dir, dataset, stage, cv_downsamples=viz_downsamples)
        return tasks_zarr, tasks_cv

    def store(data, stage):
        return store2(data, data, stage)

    # Chunk all channels and z-slices together, in square xy tiles.
    data_dct = {r: d.rechunk((1, -1, -1, zarr_tile_size, zarr_tile_size)) for r, d in data_dct.items()}

    # Get layout from one xml file.  (All layouts for all rounds should be the same.)
    logging.info('Extracting layout')
    round_name = list(round_names_dct.values())[0]
    xml = raw_data.read_xml(data_dir, dataset, round_name)
    layout = stitch.extract_layout(xml)

    # Tile the xy plane with all the FOVs using the xml layout information.
    data_adjacent_dct = {}
    for rnd, data_rnd in data_dct.items():
        data_adjacent_dct[rnd] = da.block([[[data_rnd[fov] for fov in row] for row in col] for col in layout])

    logging.info('Setting up raw storage')
    tasks_raw_zarr, tasks_raw_cv = store2(data_dct, data_adjacent_dct, 'raw')

    # Stitch each round together.  This is done immediately on a subset of data, but does use
    # dask for some parallelization.
    data_stitched = {}
    data_shape = []
    for rnd, data_rnd in data_dct.items():
        logging.info('Solving stitching for round %s', rnd)
        stitch_channel = stitch_channels_dct[rnd]
        data_stitched_rnd = stitch.stitch_matrix(data_rnd, layout, stitch_channel, stitch_overlap, stitch_min_match)
        data_stitched[rnd] = data_stitched_rnd.rechunk((-1, -1, zarr_tile_size, zarr_tile_size))
        data_shape.append(data_stitched_rnd.shape[1:])

    # Crop all rounds to the same shape.
    min_shape = np.min(data_shape, axis=0)
    crop_slices = (slice(None), ) + tuple(slice(None, v) for v in min_shape)
    data_stitched = {rnd: data_rnd[crop_slices] for rnd, data_rnd in data_stitched.items()}

    logging.info('Setting up stitched storage')
    tasks_stitched_zarr, tasks_stitched_cv = store2(data_stitched, data_stitched, 'stitched')

    data_deconv = None
    tasks_deconv_zarr = None
    tasks_deconv_cv = None
    if deconv_rounds:
        logging.info('Deconvolving')
        psfs = storage.read_psfs(data_dir)
        data_to_deconv = {rnd: data_rnd for rnd, data_rnd in data_stitched if rnd in deconv_rounds}
        data_deconv = deconvolve.deconvolve_stack(data_to_deconv,
                                                  psfs,
                                                  iters=deconv_iters,
                                                  xy_size=deconv_xy_size,
                                                  xy_num=deconv_xy_num)

        logging.info('Setting up deconv storage')
        tasks_deconv_zarr, tasks_deconv_cv = store(data_deconv, 'deconv')

    return {
        'resolution': resolution,
        'data_raw': data_dct,
        'data_raw_adjacent': data_adjacent_dct,
        'tasks_raw_zarr': tasks_raw_zarr,
        'tasks_raw_cv': tasks_raw_cv,
        'data_stitched': data_stitched,
        'tasks_stitched_zarr': tasks_stitched_zarr,
        'tasks_stitched_cv': tasks_stitched_cv,
        'data_deconv': data_deconv,
        'tasks_deconv_zarr': tasks_deconv_zarr,
        'tasks_deconv_cv': tasks_deconv_cv,
    }
