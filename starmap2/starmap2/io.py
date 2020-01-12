"""Routines for reading and writing data."""

import glob
import json
import os
import shutil

import cloudvolume
import cloudvolume.dask
import dask
import gcsfs
import h5py
import numpy as np
from skimage import transform

_GCS = None


def gcs():
    global _GCS  # pylint: disable=global-statement
    if not _GCS:
        _GCS = gcsfs.GCSFileSystem()
    return _GCS


def sm_open(fname, mode):
    if fname.startswith('gs://'):
        return gcs().open(fname, mode)
    return open(fname, mode)


def sm_glob(path, **kwargs):
    if path.startswith('gs://'):
        return gcs().glob(path, **kwargs)
    return glob.glob(path, **kwargs)


def sm_join(path, *paths):
    if path.startswith('gs://'):
        return gcs().pathsep.join([path] + list(paths))
    return os.path.join(path, *paths)


def ims_metadata(fname):
    with sm_open(fname, 'rb') as afile:
        with h5py.File(afile, 'r') as h5f:
            resolution = []
            shape = []
            metadata = h5f['DataSetInfo/Image']
            for dim_index, dim_name in zip([2, 1, 0], ['Z', 'Y', 'X']):
                ext_max = float(metadata.attrs['ExtMax%d' % dim_index].tostring())
                ext_min = float(metadata.attrs['ExtMin%d' % dim_index].tostring())
                extent = ext_max - ext_min
                pixels = int(metadata.attrs[dim_name].tostring())
                shape.append(pixels)
                resolution.append(round(1000 * extent / pixels))

            info = h5f['DataSetInfo']
            num_channels = 0
            while True:
                if f'Channel {num_channels}' not in info:
                    break
                num_channels += 1

            dtype = h5f['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data'].dtype

            return resolution, shape, num_channels, dtype


def read_hdf5(fname, group, shape):
    h5f = h5py.File(sm_open(fname, 'rb'), 'r')
    arr = h5f.get(group)
    return arr[:shape[0], :shape[1], :shape[2]]


def output_zarr(arr, path, xy_downsamples=0, **kwargs):
    if arr.ndim < 2:
        raise ValueError('Require ndim >= 2')

    clean_path(path)

    # Create top-level metadata.  Similar to BigData, but does not use setup or timepoint
    # directories.  Untested if BigDataViewer will be able to read this format.  See:
    # https://github.com/bigdataviewer/bigdataviewer-core/blob/master/BDV%20N5%20format.md
    # NOTE: This is in xyzc format, even though the rest of the code is in czyx.  I learned
    # this by looking at the attributes.json created by the Zarr N5Store library in the
    # ``to_zarr`` call below.
    factors = [(2**i, 2**i) + (1, ) * (len(arr.shape) - 2) for i in range(xy_downsamples + 1)]
    attributes = {'downsamplingFactors': factors, 'dataType': arr.dtype.name}
    with open(os.path.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file, indent=4)

    tasks = []
    for downsample in range(xy_downsamples + 1):
        store_path = os.path.join(path, 's%s' % downsample)
        # store = zarr.N5Store(store_path)
        store = store_path
        if downsample > 0:
            chunksize = arr.chunksize
            chunks = chunksize[:-2] + (chunksize[-2] // 2, chunksize[-1] // 2)
            arr_downsample = arr.map_blocks(downscale, chunks=chunks, dtype=arr.dtype)
            arr_downsample = arr_downsample.rechunk(chunksize)
        else:
            arr_downsample = arr

        tasks_downsample = arr_downsample.to_zarr(store, compute=False, overwrite=True, **kwargs)
        tasks.append(tasks_downsample)
    return tasks


def output_cv(arr, path, resolution, layer_type, max_mip=0):
    if arr.ndim != 4:
        raise ValueError('Expecting ndim == 4, czyx')

    clean_path(path)
    if path.startswith('gs://'):
        cv_path = path
    else:
        cv_path = 'file://' + path

    tasks = []
    for downsample in range(max_mip + 1):
        if downsample > 0:
            chunksize = arr.chunksize
            chunks = chunksize[:-2] + (chunksize[-2] // 2, chunksize[-1] // 2)
            print(arr.dtype, arr.shape, chunksize, chunks)
            arr = arr.map_blocks(downscale, chunks=chunks, dtype=arr.dtype)
            print(arr.dtype, arr.shape)
            arr = arr.rechunk(chunksize)
            print(arr.dtype, arr.shape)
            task = to_cloudvolume_mip(arr.T, cv_path, mip=downsample, compute=False)
            tasks.append(task)
            print()
        else:
            # Return maximum per-channel (axis=0)
            rnd_min = arr.min(axis=(1, 2, 3))
            rnd_max = arr.max(axis=(1, 2, 3))

            def write_stats(path, stats_min, stats_max):
                stats = {'min': stats_min.tolist(), 'max': stats_max.tolist()}
                with sm_open(os.path.join(path, 'stats'), 'w') as stats_file:
                    json.dump(stats, stats_file, indent=4)

            stats = dask.delayed(write_stats)(path, rnd_min, rnd_max)
            tasks.append(stats)

            task = cloudvolume.dask.to_cloudvolume(arr.T,
                                                   cv_path,
                                                   resolution=np.flip(resolution),
                                                   layer_type=layer_type,
                                                   max_mip=max_mip,
                                                   compute=False,
                                                   compress=False)  # Compression screws up threading/GIL
            tasks.append(task)
    return tasks


def downscale(chunk):
    factor = (1, ) * (len(chunk.shape) - 2) + (2, 2)
    return transform.downscale_local_mean(chunk, factor).astype(chunk.dtype)


def to_cloudvolume_mip(arr, vol_path, mip, compute=True, return_stored=False):
    vol = cloudvolume.CloudVolume(vol_path, progress=False, mip=mip)
    return arr.store(vol, lock=False, compute=compute, return_stored=return_stored)


def clean_path(path):
    try:
        shutil.rmtree(path)
    except FileNotFoundError:
        pass
    os.makedirs(path)