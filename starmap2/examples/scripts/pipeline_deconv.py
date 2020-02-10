"""Example of running stitch over a single round of data."""

import dask
from starmap2 import deconvolve
from starmap2 import storage


def main():
    data_dir = '/media/ssd/data'
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    rnd = 0
    zarr_tile_size = (-1, 32, 512, 512)
    zarr_downsamples = 2
    deconv_iters = 2
    deconv_xy_size = 256
    deconv_xy_num = 4

    data_stitched_dct, resolution = storage.read_dataset_zarr_n5(data_dir, dataset, 'stitched', rounds=[rnd])
    psfs = storage.read_psfs(data_dir)
    data_deconv_dct = deconvolve.deconvolve_round(data_stitched_dct,
                                                  psfs,
                                                  iters=deconv_iters,
                                                  xy_size=deconv_xy_size,
                                                  xy_num=deconv_xy_num)

    deconv_task = storage.write_round_zarr_n5(data_deconv_dct, resolution, data_dir, dataset, 'deconv', rnd,
                                              zarr_tile_size, zarr_downsamples)
    return dask.compute(deconv_task)


if __name__ == "__main__":
    main()
