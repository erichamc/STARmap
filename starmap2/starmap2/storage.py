"""Methods to retreive and store processed datasets.

This module does not interface with the raw datasets.  See the `raw_data` module.

Processed data is stored as single xarray.Datasets in zarr format, except for the initial stitched data.
Initial stitched data is written round-by-round into zarr Storage, with an independent xarray.Dataset
per round using zarr group names 'R{round}'.

For viewing in neuroglancer, processed datasets are rewritten as CloudVolumes, with finer chunking.
"""

import json
import logging
import os
import re

import cloudvolume
import cloudvolume.dask
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
from skimage import transform
import xarray as xr

from starmap2 import io

ROUND_DIR_RE = re.compile(r'^R(?P<rnd>\d+)$')
DATA_NAME = 'data'  # Common name give to all single-dataarray datasets.
DEFAULT_CHUNKS = {'round': 1, 'channel': -1, 'z': 64, 'y': 512, 'x': 512}
DEFAULT_CV_CHUNKS = {'channel': -1, 'z': 16, 'y': 256, 'x': 256}  # Finer chunking for fast browser loading

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Error occurred while access dataset storage."""


class ProcessedDataPath:
    def __init__(self, data_dir, dataset):
        self.data_dir = data_dir
        self.dataset = dataset

    def stage(self, stage, key):
        return io.join(self.data_dir, 'processed', self.dataset, stage, key)

    def psf(self, psf_set):
        return io.join(self.data_dir, 'psf', psf_set)


def read_stitch(paths, name='image'):
    data = [read_array(p, name) for p in paths]

    # Trim all rounds to be the same size in zyx to create a uniform
    # volume.  This is needed, as each round's final stitched volume
    # may have a few pixels different size in each direction.
    z_min = min(len(data_rnd.z) for data_rnd in data)
    y_min = min(len(data_rnd.y) for data_rnd in data)
    x_min = min(len(data_rnd.x) for data_rnd in data)
    slices = {'z': slice(z_min), 'y': slice(y_min), 'x': slice(x_min)}

    data = [d[slices] for d in data]
    return xr.concat(data, dim='volume')


def write_array_all(objs, path, overwrite=False):
    return [write_array(obj, path, overwrite=overwrite) for obj in objs]


def write_array(obj, path, overwrite=False):
    obj_path = io.join(path, obj.name)
    if overwrite:
        io.rmtree(obj_path, ignore_errors=True)
    mode = 'w' if overwrite else None
    # TODO: When multi-indices are supported in I/O, remove this and its complement in `read_array`
    if 'volume' in obj.dims:
        logger.warning('Removing `volume` multi-index during write of %s', obj_path)
        obj = obj.reset_index('volume')
    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for name, coord in obj.coords.items():
        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            logger.warning('Running dask compute for coordinate `%s` during write of %s', name, obj_path)
            obj.coords[name] = obj.coords[name].compute()

    return obj.to_dataset().to_zarr(obj_path, mode=mode, compute=False)


def write_df_all(objs, path, overwrite=False):
    return [write_df(obj, path, overwrite=overwrite) for obj in objs]


def write_df(obj, path, overwrite=False):
    obj_path = io.join(path, obj.name)
    if overwrite:
        io.rmtree(obj_path, ignore_errors=True)
    return obj.to_parquet(obj_path, compute=False)


def read_array(path, name='image'):
    obj_path = io.join(path, name)
    obj = xr.open_zarr(obj_path)
    obj = obj[name]
    # TODO: When multi-indices are supported in I/O, remove this and its complement in `write_array`
    if 'volume' in obj.dims:
        logger.warning('Adding `volume` metaindex during read of %s', obj_path)
        obj = obj.set_index({'volume': ('round', 'channel')})
    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for name, coord in obj.coords.items():
        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            logger.warning('Running dask compute for coordinate `%s` during read of %s', name, obj_path)
            obj.coords[name] = obj.coords[name].compute()

    return obj


def read_df(path, name='image'):
    obj_path = io.join(path, name)
    return dd.read_parquet(obj_path)


def read_psfs(path):
    path = io.join(path, 'xarray')
    return xr.open_zarr(path)[DATA_NAME]


def write_raw(arr, path, overwrite=False):
    mode = 'w' if overwrite else None
    path = io.join(path, 'zarr')
    return arr.to_dataset(name=DATA_NAME).to_zarr(path, mode=mode, compute=False)


def read_raw(path):
    path = io.join(path, 'zarr')
    return da.from_zarr(path)[DATA_NAME]


def write_cloud_volume(data, path, downsamples=0, chunks=None, offset=0, dtype=np.uint16, overwrite=False):
    if chunks is None:
        chunks = DEFAULT_CV_CHUNKS
    tasks = []
    path = io.join(path, 'cv')
    for rnd in data.coords['round'].values:
        path_rnd = io.join(path, f'R{rnd}')
        counts = data[{'round': rnd}]
        tasks.append(_write_cloud_volume_round(counts, path_rnd, downsamples, chunks, offset, dtype, overwrite))
    return tasks


def _write_cloud_volume_round(counts, path, downsamples, chunks, offset, dtype, overwrite):
    if overwrite and io.exists(path):
        io.rmtree(path, ignore_errors=False)
    io.makedirs(path)
    resolution = counts.attrs['resolution']

    info = np.iinfo(dtype)
    arr = (counts + offset).clip(info.min, info.max).astype(dtype)
    tasks = [calc_and_write_stats(arr, path)]

    arr = arr.chunk(chunks)

    # Swap into dask arrays now, as the code below, especially around the re-chunking of downscaling
    # is expressed easier in that paradigm.
    assert arr.dims == ('channel', 'z', 'y', 'x')
    arr = arr.data

    if io.is_local(path):
        cv_path = 'file://' + path
    else:
        cv_path = path

    for downsample in range(downsamples + 1):
        if downsample == 0:
            task_toplevel = to_cloudvolume(arr.T,
                                           cv_path,
                                           resolution=np.flip(resolution),
                                           layer_type='image',
                                           max_mip=downsamples,
                                           compute=False,
                                           compress=False)
            tasks.append(task_toplevel)
        else:
            arr = downscale_array(arr)
            task_downsample = write_cloudvolume_mip(
                arr.T,
                cv_path,
                mip=downsample,
                compute=False,
                compress=False,
            )
            tasks.append(task_downsample)
    return tasks


def write_cloudvolume_mip(arr, vol_path, mip, compute=True, return_stored=False, compress=None):
    vol = cloudvolume.CloudVolume(vol_path, progress=False, mip=mip, compress=compress)
    return arr.store(vol, lock=False, compute=compute, return_stored=return_stored)


def to_cloudvolume(arr,
                   cloudpath,
                   resolution=(1, 1, 1),
                   voxel_offset=(0, 0, 0),
                   layer_type=None,
                   encoding='raw',
                   max_mip=0,
                   compute=True,
                   return_stored=False,
                   **kwargs):
    if not da.core._check_regular_chunks(arr.chunks):  # pylint: disable=protected-access
        raise ValueError('Attempt to save array to cloudvolume with irregular '
                         'chunking, please call `arr.rechunk(...)` first.')

    if not layer_type:
        if arr.dtype in (np.bool, np.uint32, np.uint64, np.uint16):
            layer_type = 'segmentation'
        elif np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating):
            layer_type = 'image'
        else:
            raise ValueError('Unsupported layer_type for CloudVolume: %s' % layer_type)

    if arr.ndim == 3:
        num_channels = 1
        chunk_size = arr.chunksize
    elif arr.ndim == 4:
        num_channels = arr.shape[-1]
        chunk_size = arr.chunksize[:3]
    else:
        raise ValueError('CloudVolume only supports 3 or 4 dimensions.  Array has %d.' % arr.ndim)

    info = cloudvolume.CloudVolume.create_new_info(num_channels,
                                                   layer_type,
                                                   arr.dtype.name,
                                                   encoding,
                                                   resolution,
                                                   voxel_offset,
                                                   arr.shape[:3],
                                                   chunk_size=chunk_size,
                                                   max_mip=max_mip)

    vol = _create_cloudvolume(cloudpath, info, **kwargs)
    return arr.store(vol, lock=False, compute=compute, return_stored=return_stored)


def _create_cloudvolume(cloudpath, info, **kwargs):
    """Create cloudvolume and commit metadata."""
    vol = cloudvolume.CloudVolume(cloudpath, info=info, progress=False, **kwargs)

    vol.commit_info()  # pylint: disable=no-member
    vol.provenance.processing = [{'method': 'starmap2.storage.to_cloudvolume'}]  # pylint: disable=no-member
    vol.commit_provenance()  # pylint: disable=no-member
    return vol


def calc_and_write_stats(arr, path):
    # Write statisics per channel for display purposes.  Note that distributed quantile functions
    # are only approximate.
    # The da.percentile function doesn't allow multi-dimensional arrays or using an axis parameter,
    # so a ravel is needed within a loop over channel.  The '.T' (transpose) at the end means
    # the result has the same form as:
    # quantiles = np.percentile(arr, range(0, 101, 1), axis=(1,2,3))
    quantiles = da.stack(da.percentile(arr_chn.data.ravel(), range(0, 101, 1)) for arr_chn in arr).T
    arr_min = da.nanmin(arr, axis=(1, 2, 3))
    arr_max = da.nanmax(arr, axis=(1, 2, 3))
    return dask.delayed(write_stats)(path, quantiles, arr_min, arr_max)


def write_stats(path, quantiles, chn_min, chn_max):
    io.makedirs(path, exist_ok=True)
    stats = {'quantiles': quantiles.tolist(), 'min': chn_min.tolist(), 'max': chn_max.tolist()}
    with io.fopen(os.path.join(path, 'stats.json'), 'w') as stats_file:
        json.dump(stats, stats_file, indent=4)


def downscale_array(arr):
    chunksize = arr.chunksize
    updated_chunks = downscale_chunks(arr.chunks)
    return arr.map_blocks(downscale, chunks=updated_chunks, dtype=arr.dtype).rechunk(chunksize)


def downscale_chunks(chunks):
    # (v - v//2) divides by two, rounding up.  This is what skimage.transform.downscale_local_mean does.
    half = lambda c: tuple((v - v // 2) for v in c)
    return chunks[:-2] + tuple((half(chunks[-2]), half(chunks[-1])))


def downscale(chunk):
    factor = (1, ) * (len(chunk.shape) - 2) + (2, 2)
    return transform.downscale_local_mean(chunk, factor).astype(chunk.dtype)
