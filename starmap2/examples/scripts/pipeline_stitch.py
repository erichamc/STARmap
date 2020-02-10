"""Example of running stitch over a single round of data."""

import dask
from starmap2 import terastitch


def main():
    data_dir = '/media/ssd/data'
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    rnd = 0
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'
    stitch_channel = 0

    tiff_shape = (256, 2048, 2048)
    num_threads_convert = 2
    zarr_tile_size = (-1, 32, 512, 512)
    zarr_downsamples = 2

    stitch_task = terastitch.stitch_round(data_dir,
                                          dataset,
                                          rnd,
                                          round_name,
                                          stitch_channel,
                                          tiff_shape,
                                          num_threads_convert,
                                          zarr_tile_size,
                                          zarr_downsamples,
                                          debug=False)

    return dask.compute(stitch_task)


if __name__ == "__main__":
    main()
