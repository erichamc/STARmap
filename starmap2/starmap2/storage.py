import json
import logging
import os
import re

import cloudvolume
import cloudvolume.dask
import dask
import dask.array as da
import h5py
import numpy as np
from skimage import transform
import skimage.io
import zarr

from . import io

ROUND_DIR_RE = re.compile(r'^R(?P<rnd>\d+)$')

FIJI_PSF_FILE_LIST = [
    'fiji/PSF-Channel0-809nm-64px.tif',
    'fiji/PSF-Channel1-594nm-64px.tif',
    'fiji/PSF-Channel2-685nm-64px.tif',
    'fiji/PSF-Channel3-521nm-64px.tif',
]


def read_psfs(data_dir):
    def read_tiff(basename):
        path = io.join(data_dir, 'psf', basename)
        with io.fopen(path, 'rb') as tiff_file:
            return skimage.io.imread(tiff_file, plugin='tifffile')  # Plugin needed to read 3-d data properly.

    # TIFF data is returned in zyx format
    return np.stack([read_tiff(f) for f in FIJI_PSF_FILE_LIST])


def read_hdf5(fname, group, shape):
    h5f = h5py.File(io.fopen(fname, 'rb'), 'r')
    arr = h5f.get(group)
    try:
        return arr[:shape[0], :shape[1], :shape[2]]
    except Exception as error:
        #raise RuntimeError('Trouble reading group %s from file %s' % (group, fname)) from error
        logging.error('Trouble reading group %s from file %s:\n%s', group, fname, error)
        return np.zeros(shape)


def dataset_path(data_dir, dataset, stage, rnd=None, fov=None):
    path = io.join(data_dir, 'processed', dataset, stage)
    if rnd is not None:
        path = io.join(path, f'R{rnd}')
    if fov is not None:
        path = io.join(path, f'F{fov}')
    return path


def read_dataset_zarr(data_dir, dataset, stage, rounds=None):
    if rounds is None:
        rounds = get_zarr_rounds(data_dir, dataset, stage)
    data_dct = {}
    for rnd in rounds:
        path = dataset_path(data_dir, dataset, stage, rnd)
        zarr_path = io.join(path, 'zarr')
        data_dct[rnd] = da.from_zarr(zarr_path)
    return data_dct


def read_dataset_zarr_n5(data_dir, dataset, stage, rounds=None):
    if rounds is None:
        rounds = get_zarr_rounds(data_dir, dataset, stage)
    data_dct = {}
    resolution = None
    first = True
    for rnd in rounds:
        data_dct[rnd] = read_round_zarr_n5(data_dir, dataset, stage, rnd)
        if first:
            path = dataset_path(data_dir, dataset, stage, rnd)
            zarr_path_attr = io.join(path, 'zarr_n5')
            resolution = dask.delayed(read_zarr_n5_resolution)(zarr_path_attr)
            first = False
    return data_dct, resolution


def read_round_zarr_n5(data_dir, dataset, stage, rnd):
    path = dataset_path(data_dir, dataset, stage, rnd)
    zarr_path = io.join(path, 'zarr_n5', 's0')  # s0 is full resolution
    store = zarr.N5Store(zarr_path)
    return da.from_zarr(store)


def get_zarr_rounds(data_dir, dataset, stage):
    rounds = []
    base_path = dataset_path(data_dir, dataset, stage)
    for round_dir in io.listdir(base_path):
        match = ROUND_DIR_RE.match(round_dir)
        if not match:
            raise ValueError('Did not understand round directory "%s" within "%s"' % (round_dir, base_path))
        rounds.append(int(match.group('rnd')))
    return rounds


def write_dataset_zarr(arr_dct, data_dir, dataset, stage):
    tasks = []
    for rnd, arr in arr_dct.items():
        tasks.append(write_round_zarr(arr, data_dir, dataset, stage, rnd))
    return tasks


def write_dataset2_zarr(arr, data_dir, dataset, stage):
    tasks = []
    for rnd, arr_rnd in enumerate(arr):
        tasks.append(write_round_zarr(arr_rnd, data_dir, dataset, stage, rnd))
    return tasks


def write_round_zarr(arr, data_dir, dataset, stage, rnd):
    path = dataset_path(data_dir, dataset, stage, rnd)
    zarr_path = io.join(path, 'zarr')
    return write_zarr(arr, zarr_path)


def write_zarr(arr, path, **kwargs):
    return arr.to_zarr(path, compute=False, overwrite=True, **kwargs)


def write_dataset_zarr_n5(arr_dct, resolution, data_dir, dataset, stage, zarr_tile_size, zarr_downsamples):
    tasks = []
    for rnd, arr in arr_dct.items():
        tasks.append(
            write_round_zarr_n5(arr, resolution, data_dir, dataset, stage, rnd, zarr_tile_size, zarr_downsamples))
    return tasks


def write_dataset2_zarr_n5(arr, resolution, data_dir, dataset, stage, zarr_tile_size, zarr_downsamples):
    tasks = []
    for rnd, arr_rnd in enumerate(arr):
        tasks.append(
            write_round_zarr_n5(arr_rnd, resolution, data_dir, dataset, stage, rnd, zarr_tile_size, zarr_downsamples))
    return tasks


def write_round_zarr_n5(arr, resolution, data_dir, dataset, stage, rnd, zarr_tile_size, zarr_downsamples):
    path = dataset_path(data_dir, dataset, stage, rnd)
    zarr_path = io.join(path, 'zarr_n5')
    return write_zarr_n5(arr, resolution, zarr_path, zarr_tile_size, zarr_downsamples)


def write_zarr_n5(arr, resolution, path, zarr_tile_size, zarr_downsamples, **kwargs):
    if arr.ndim != 4:
        raise ValueError('Expecting 4 dimensions (czyx), got shape=%s' % arr.shape)
    tasks = []

    # Write statisics per channel for display purposes.  Note that distributed quantile functions
    # are only approximate.
    # The da.percentile function doesn't allow multi-dimensional arrays or using an axis parameter,
    # so a ravel is needed within a loop over channel.  The '.T' (transpose) at the end means
    # the result has the same form as:
    # quantile_20 = np.percentile(arr, range(0, 101, 5), axis=(1,2,3))
    quantile_20 = da.stack(da.percentile(arr_rnd.ravel(), range(0, 101, 5)) for arr_rnd in arr).T
    tasks.append(dask.delayed(write_stats)(path, quantile_20))

    arr = arr.rechunk(zarr_tile_size)

    # Create top-level metadata.  Similar to BigData, but does not use setup or timepoint
    # directories.  Untested if BigDataViewer will be able to read this format.  See:
    # https://github.com/bigdataviewer/bigdataviewer-core/blob/master/BDV%20N5%20format.md
    # NOTE: This is in xyzc format, even though the rest of the code is in czyx.  I learned
    # this by looking at the attributes.json created by the Zarr N5Store library in the
    # ``to_zarr`` call below.
    factors = [(2**i, 2**i) + (1, ) * (len(arr.shape) - 2) for i in range(zarr_downsamples + 1)]
    resolution_xyzc = tuple(reversed(resolution)) + (1, )
    attributes = {
        'downsamplingFactors': factors,
        'dataType': arr.dtype.name,
        'axes': ['x', 'y', 'z', 'c^'],
        'units': ['nm', 'nm', 'nm', ''],
        'resolution': resolution_xyzc,
    }
    tasks.append(dask.delayed(write_attributes)(path, attributes))

    for downsample in range(zarr_downsamples + 1):
        store_path = os.path.join(path, 's%s' % downsample)
        store = zarr.N5Store(store_path)
        if downsample > 0:
            arr = downscale_array(arr)
        tasks_downsample = arr.to_zarr(store, compute=False, overwrite=True, compression='gzip', **kwargs)
        tasks.append(tasks_downsample)
    return tasks


def read_zarr_n5_resolution(path):
    with io.fopen(io.join(path, 'attributes.json'), 'r') as attr_file:
        attributes = json.load(attr_file)
    resolution_xyzc = attributes['resolution']
    return np.flip(resolution_xyzc[:3])  # Returns as z, y, x


def write_attributes(path, attributes):
    io.makedirs(path, exist_ok=True)
    with io.fopen(io.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file, indent=4)


def write_stats(path, quantile_20):
    io.makedirs(path, exist_ok=True)
    stats = {'quantile_20': quantile_20.tolist()}
    with io.fopen(os.path.join(path, 'stats.json'), 'w') as stats_file:
        json.dump(stats, stats_file, indent=4)


def write_dataset_cv(arr_dct, resolution, data_dir, dataset, stage, cv_downsamples=0):
    tasks = []
    for rnd, arr in arr_dct.items():
        tasks_rnd = write_dataset_round_cv(arr, resolution, data_dir, dataset, stage, rnd, cv_downsamples)
        tasks.append(tasks_rnd)
    return tasks


def write_dataset2_cv(arr, resolution, data_dir, dataset, stage, cv_downsamples=0):
    tasks = []
    for rnd, arr_rnd in enumerate(arr):
        tasks_rnd = write_dataset_round_cv(arr_rnd, resolution, data_dir, dataset, stage, rnd, cv_downsamples)
        tasks.append(tasks_rnd)
    return tasks


def write_dataset_round_cv(arr, resolution, data_dir, dataset, stage, rnd, cv_downsamples=0):
    path = dataset_path(data_dir, dataset, stage, rnd)
    cv_path = io.join(path, 'cv')
    return write_cv(arr, cv_path, resolution, 'image', cv_downsamples)


def write_cv(arr, path, resolution, layer_type, max_mip=0):
    if arr.ndim != 4:
        raise ValueError('Expecting 4 dimensions (czyx), got shape=%s' % arr.shape)

    arr = arr.rechunk((-1, 32, 256, 256))
    io.rmtree(path, ignore_errors=True)
    io.makedirs(path)

    if io.is_local(path):
        cv_path = 'file://' + path
    else:
        cv_path = path

    tasks = []
    for downsample in range(max_mip + 1):
        if downsample == 0:
            # Return min and max per-channel (axis=0)
            rnd_min = arr.min(axis=(1, 2, 3))
            rnd_max = arr.max(axis=(1, 2, 3))
            task_stats = dask.delayed(write_stats)(path, rnd_min, rnd_max)
            tasks.append(task_stats)

            task_toplevel = cloudvolume.dask.to_cloudvolume(arr.T,
                                                            cv_path,
                                                            resolution=np.flip(resolution),
                                                            layer_type=layer_type,
                                                            max_mip=max_mip,
                                                            compute=False,
                                                            compress=False)
            tasks.append(task_toplevel)
        else:
            arr = downscale_array(arr)
            task_downsample = write_cloudvolume_mip(arr.T,
                                                    cv_path,
                                                    mip=downsample,
                                                    compute=False,
                                                    compress=False,
                                                    depends_on=task_toplevel)
            tasks.append(task_downsample)
    return tasks


def write_cloudvolume_mip(arr, vol_path, mip, compute=True, return_stored=False, compress=None, depends_on=None):
    vol = dask.delayed(_create_cloudvolume)(vol_path, mip, compress, depends_on)
    return arr.store(vol, lock=False, compute=compute, return_stored=return_stored)


def _create_cloudvolume(vol_path, mip, compress, unused_depends_on):
    # depends_on is not used -- it's a fake dependency so that storage of downsampled data occurs
    # only after full resolution data is stored.  The dependency is primarily on the info file, which
    # is needed during write of the downsampled data.
    return cloudvolume.CloudVolume(vol_path, progress=False, mip=mip, compress=compress)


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
