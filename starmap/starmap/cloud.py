import json
import os
import shutil

import dask
import dask.array as da
import zarr

from . import dasklib


def output_zarr(arr, path, xy_downsamples=0, **kwargs):
    if arr.ndim < 2:
        raise ValueError('Require ndim >= 2')

    try:
        shutil.rmtree(path)
    except FileNotFoundError:
        pass
    os.makedirs(path)


    # Create top-level metadata.  Similar to BigData, but does not use setup or timepoint
    # directories.  Untested if BigDataViewer will be able to read this format.  See:
    # https://github.com/bigdataviewer/bigdataviewer-core/blob/master/BDV%20N5%20format.md
    # NOTE: This is in xyzc format, even though the rest of the code is in czyx.  I learned
    # this by looking at the attributes.json created by the Zarr N5Store library in the
    # ``to_zarr`` call below.
    factors = [(2**i, 2**i) + (1,) * (len(arr.shape) - 2)
               for i in range(xy_downsamples + 1)]
    attributes = {'downsamplingFactors': factors, 'dataType': arr.dtype.name}
    with open(os.path.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file, indent=4)

    def downscale_zarr(chunk):
        factor = (1,) * (len(chunk.shape) - 2) + (2, 2)
        return transform.downscale_local_mean(chunk, factor)

    tasks = []
    for downsample in range(xy_downsamples + 1):
        store_path = os.path.join(path, 's%s' % downsample)
        store = zarr.N5Store(store_path)
        if downsample > 0:
            chunksize = arr.chunksize
            chunks = chunksize[:-2] + (chunksize[-2] // 2, chunksize[-1] // 2)
            arr_downsample = arr.map_blocks(downscale_zarr, chunks=chunks, dtype=arr.dtype)
            # Should we rechunk back to original chunksize?
            arr_downsample = arr_downsample.rechunk(chunksize)
        else:
            arr_downsample = arr
        task = arr_downsample.to_zarr(store, compute=False, compression='gzip', overwrite=True, **kwargs)
        tasks.append(task)
    return tasks


def output_cv_raw(arr, path, resolution, max_mip=0):

    def downscale_cv(chunk):
        factor = (2, 2) + (1,) * (len(chunk.shape) - 2)
        return transform.downscale_local_mean(chunk, factor)

    tasks = []
    for rnd in range(arr.shape[0]):
        arr_rnd = arr[rnd]
        arr_rnd = da.transpose(arr_rnd)
        for downsample in range(max_mip + 1):
            if downsample > 0:
                chunksize = arr_rnd.chunksize
                chunks = (chunksize[0] // 2, chunksize[1] // 2) + chunksize[:2]
                arr_downsample = arr_rnd.map_blocks(downscale_cv, chunks=chunks, dtype=arr.dtype)
                # Should we rechunk back to original chunksize?
                arr_downsample = arr_downsample.rechunk(chunksize)
                task = dasklib.dask_to_cloudvolume_mip(arr_downsample, path, downsample)
                tasks.append(task)
            else:
                # rnd_min = arr_rnd.min()
                # rnd_max = arr_rnd.max()

                # def write_stats(path, stats_min, stats_max):
                #     stats = {'min': stats_min, 'max': stats_max}
                #     with open(os.path.join(path, 'stats'), 'w') as stats_file:
                #         json.dump(stats, stats_file, indent=4)

                # stats = dask.delayed(write_stats)(path, rnd_min, rnd_max)
                # tasks.append(stats)

                task = dasklib.dask_to_cloudvolume(arr_rnd, path, resolution, max_mip=max_mip, compute=False)
                tasks.append(task)
    return tasks
