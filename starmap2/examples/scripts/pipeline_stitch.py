"""Example of running stitch over a single round of data."""

import dask
from starmap2 import terastitch


def main():
    data_dir = '/media/ssd/data'
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    rnd = 0
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'
    stitch_channel = 4

    tiff_shape = (256, 2048, 2048)
    num_threads_convert = 2
    zarr_tile_size = (-1, 32, 512, 512)
    zarr_downsamples = 2

    tasks_stitch = terastitch.stitch_round(data_dir,
                                           dataset,
                                           rnd,
                                           round_name,
                                           stitch_channel,
                                           tiff_shape,
                                           num_threads_convert,
                                           debug=False)
    ((resolution, dtype), ) = dask.compute(tasks_stitch)

    tasks_convert = terastitch.tiff_to_zarr(data_dir, dataset, rnd, tiff_shape, dtype, resolution, zarr_tile_size,
                                            zarr_downsamples)
    dask.compute(tasks_convert)


if __name__ == "__main__":
    main()
