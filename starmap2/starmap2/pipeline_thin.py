from starmap2 import deconvolve
from starmap2 import storage
from starmap2 import terastitch


def run(data_dir, dataset, round_names_dct, stitch_channels_dct, deconv_iters, deconv_xy_size, deconv_xy_num):

    zarr_tile_size = (-1, 32, 512, 512)
    zarr_downsamples = 2

    stitch_tasks = terastitch.stitch(data_dir,
                                     dataset,
                                     round_names_dct,
                                     stitch_channels_dct,
                                     tiff_shape=(256, 2048, 2048),
                                     num_threads_convert=2,
                                     zarr_tile_size=zarr_tile_size,
                                     zarr_downsamples=zarr_downsamples)

    # TODO: Return this directly from terastitch.stitch
    data_stitched_dct, resolution = storage.read_dataset_zarr_n5(data_dir,
                                                                 dataset,
                                                                 'stitched',
                                                                 rounds=round_names_dct.keys())
    psfs = storage.read_psfs(data_dir)
    data_deconv_dct = deconvolve.deconvolve_stack(data_stitched_dct,
                                                  psfs,
                                                  iters=deconv_iters,
                                                  xy_size=deconv_xy_size,
                                                  xy_num=deconv_xy_num)

    deconv_tasks = storage.write_dataset_zarr_n5(data_deconv_dct, resolution, data_dir, dataset, 'deconv',
                                                 zarr_tile_size, zarr_downsamples)
    return stitch_tasks, deconv_tasks
