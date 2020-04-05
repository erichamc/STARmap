"""Access methods to retreive and storage datasets."""

import json
import os
import re

import cloudvolume
import cloudvolume.dask
import dask
import dask.array as da
import numpy as np
from skimage import transform
import xarray as xr
import zarr

from starmap2 import io
from starmap2 import io_lib
from starmap2 import raw_data

ROUND_DIR_RE = re.compile(r'^R(?P<rnd>\d+)$')


class StorageError(Exception):
    """Error occurred while access dataset storage."""


class ProcessedDataPath:
    def __init__(self, data_dir, dataset):
        self.data_dir = data_dir
        self.dataset = dataset

    def stage(self, stage, key, rnd=None):
        path = io.join(self.data_dir, 'processed', self.dataset, stage, key)
        if rnd is not None:
            path = io.join(path, f'R{rnd}')
        return path

    def fname_psf(self, psf_set):
        return io.join(self.data_dir, 'psf', psf_set, 'data.zarr')


def read_psfs(data_path, subdir, wavelengths_nm=None):
    fname = data_path.fname_psf(subdir)
    psfs = xr.open_zarr(fname).psf  # TODO: Write these in xarray
    if wavelengths_nm:
        psfs = psfs.sel(wavelength_nm=wavelengths_nm)
    return psfs.values


def read_stitch(data_path, key):
    path = data_path.stage('stitch', key)
    rnds = get_rounds(path)
    data = []
    for rnd in rnds:
        path_rnd = io.join(path, f'R{rnd}')
        data.append(xr.open_zarr(path_rnd))
    return data


def write_stitch(data_path, key, data, chunks=(-1, 64, 256, 256)):
    tasks = []
    path = data_path.stage('stitch', key)
    for rnd, xarr in enumerate(data):
        xds = xarr.chunk(chunks).to_dataset(name='counts')
        path_rnd = io.join(path, f'R{rnd}')
        tasks.append(xds.to_zarr(path_rnd, compute=False))
    return tasks


def get_rounds(path):
    rounds = []
    for round_dir in io.listdir(path):
        match = ROUND_DIR_RE.match(round_dir)
        if not match:
            raise StorageError('Did not understand round directory "%s" within "%s"' % (round_dir, path))
        rounds.append(int(match.group('rnd')))
    return sorted(rounds)


def raw_to_tiff(raw_data_path, processed_data_path, key='default'):
    dirname_tiff = processed_data_path.stage('raw_tiff', key)
    if io.exists(dirname_tiff):
        io.rmtree(dirname_tiff, ignore_errors=False)
    io.makedirs(dirname_tiff)

    tasks = []
    data_dct, _, fov_len = raw_data_path.read_stack(raw_data_path)
    for rnd, data_rnd_dct in data_dct.items():
        round_name = raw_data_path.round_data(rnd)
        for fov, data_fov in data_rnd_dct.items():
            data_fov_list = []
            fov_name = f'F{fov:0{fov_len}}'
            for chn, data_chn in enumerate(data_fov):
                data_fov_list.append(data_chn)
                chn_name = f'C{chn}'
                tasks.append(write_tiff(dirname_tiff, round_name, fov_name, chn_name, data_chn))
            data_max = da.max(da.stack(data_fov_list), axis=0)
            tasks.append(write_tiff(dirname_tiff, round_name, fov_name, 'max', data_max))

        fname_xml = raw_data_path.fname_xml(round_name)
        fname_bat = raw_data_path.fname_bat(round_name)

        def copy_file(fname):
            fname_remote = io.join(dirname_tiff, io.basename(fname))
            tasks.append(dask.delayed(io.copy)(fname, fname_remote))

        copy_file(fname_xml)
        copy_file(fname_bat)
    return tasks


@dask.delayed
def write_tiff(dirname_tiff, round_name, fov_name, chn_name, data):
    basename = '%s_%s_%s.tif' % (round_name, fov_name, chn_name)
    filename = io.join(dirname_tiff, basename)
    io_lib.write_tiff(filename, data)


class DataWriter:
    """Interface for writing datasets made of rounds comprised of dask arrays."""

    writer_type = None

    def __init__(self, resolution, data_dir, dataset, stage, tile_size, downsamples=None):
        self.resolution = resolution
        self.data_dir = data_dir
        self.dataset = dataset
        self.stage = stage
        self.tile_size = tile_size
        self.downsamples = downsamples if downsamples is not None else 0

    def write_dataset(self, arr_dct):
        return [self.write_round(rnd, arr) for rnd, arr in arr_dct.items()]

    def write_dataset2(self, arr):
        return [self.write_round(rnd, arr) for rnd, arr in enumerate(arr)]

    def write_round(self, rnd, arr):
        path = dataset_path(self.data_dir, self.dataset, self.stage, rnd=rnd)
        path = io.join(path, self.writer_type)
        return self.write(arr, path)

    def write(self, arr, path):
        raise NotImplementedError


class CvWriter(DataWriter):
    """Writes datasets as rounds stored in precomputed CloudVolume format."""

    writer_type = 'cv'

    def write(self, arr, path):
        if arr.ndim != 4:
            raise StorageError('CvWriter xpecting 4 dimensions (czyx), got shape=%s' % arr.shape)
        tasks = []

        if io.exists(path):
            io.rmtree(path, ignore_errors=True)
        io.makedirs(path)

        dtype = np.uint16
        info = np.iinfo(dtype)
        arr = da.clip(arr, info.min, info.max).astype(dtype)

        tasks.append(calc_and_write_stats(arr, path))

        if io.is_local(path):
            cv_path = 'file://' + path
        else:
            cv_path = path

        arr = arr.rechunk(self.tile_size)

        for downsample in range(self.downsamples + 1):
            if downsample == 0:
                task_toplevel = to_cloudvolume(arr.T,
                                               cv_path,
                                               resolution=np.flip(self.resolution),
                                               layer_type='image',
                                               max_mip=self.downsamples,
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


class DataReader:
    """Interface for reading datasets made of rounds comprised of dask arrays."""

    reader_type = None

    def __init__(self, data_dir, dataset, stage):
        self.data_dir = data_dir
        self.dataset = dataset
        self.stage = stage

    def read_dataset(self, rnds=None):
        if rnds is None:
            rnds = get_rounds(self.data_dir, self.dataset, self.stage)
        arr_dct = {}
        resolution_dct = {}
        for rnd in rnds:
            arr_rnd, resolution_rnd = self.read_round(rnd)
            arr_dct[rnd] = arr_rnd
            resolution_dct[rnd] = resolution_rnd
        return arr_dct, resolution_dct

    def read_round(self, rnd):
        path = dataset_path(self.data_dir, self.dataset, self.stage, rnd=rnd)
        path = io.join(path, self.reader_type)
        return self.read(path)

    def read(self, path):
        raise NotImplementedError


class ZarrReader(DataReader):
    """Reads datasets from rounds stored in zarr format."""

    reader_type = 'zarr'

    def read(self, path):
        resolution = dask.delayed(read_zarr_resolution)(path)
        return da.from_zarr(path), resolution


def read_zarr_resolution(path):
    with io.fopen(io.join(path, 'attributes.json'), 'r') as attr_file:
        attributes = json.load(attr_file)
    return attributes['resolution']


class ZarrWriter(DataWriter):
    """Writes datasets as rounds stored in zarr format."""

    writer_type = 'zarr'

    def write(self, arr, path):
        if self.downsamples != 0:
            raise StorageError('ZarrWriter does not support downsampling')
        arr = arr.rechunk(self.tile_size)
        tasks = []
        tasks.append(to_zarr(arr, path, compute=False, overwrite=True))
        tasks.append(dask.delayed(write_zarr_resolution)(path, self.resolution))
        return tasks


def write_zarr_resolution(path, resolution):
    attributes = {'resolution': resolution}
    with io.fopen(io.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file)


class ZarrN5Reader(DataReader):
    """Reads datasets from rounds stored in zarr N5 format."""

    reader_type = 'zarr_n5'

    def read(self, path):
        resolution = dask.delayed(read_zarr_n5_resolution)(path)
        path_data = io.join(path, 's0')  # s0 is full resolution
        store = zarr.N5Store(path_data)
        return da.from_zarr(store), resolution


def read_zarr_n5_resolution(path):
    with io.fopen(io.join(path, 'attributes.json'), 'r') as attr_file:
        attributes = json.load(attr_file)
    resolution_xyzc = attributes['resolution']
    return np.flip(resolution_xyzc[:3])  # Returns as z, y, x


class ZarrN5Writer(DataWriter):
    """Writes datasets as rounds stored in zarr N5 format."""

    writer_type = 'zarr_n5'

    def write(self, arr, path):
        if arr.ndim != 4:
            raise StorageError('ZarrN5Writer xpecting 4 dimensions (czyx), got shape=%s' % arr.shape)
        tasks = []

        tasks.append(calc_and_write_stats(arr, path))

        arr = arr.rechunk(self.tile_size)

        # Create top-level metadata.  Similar to BigData, but does not use setup or timepoint
        # directories.  Untested if BigDataViewer will be able to read this format.  See:
        # https://github.com/bigdataviewer/bigdataviewer-core/blob/master/BDV%20N5%20format.md
        # NOTE: This is in xyzc format, even though the rest of the code is in czyx.  I learned
        # this by looking at the attributes.json created by the Zarr N5Store library in the
        # ``to_zarr`` call below.
        factors = [(2**i, 2**i) + (1, ) * (len(arr.shape) - 2) for i in range(self.downsamples + 1)]
        resolution_xyzc = tuple(reversed(self.resolution)) + (1, )
        attributes = {
            'downsamplingFactors': factors,
            'dataType': arr.dtype.name,
            'axes': ['x', 'y', 'z', 'c^'],
            'units': ['nm', 'nm', 'nm', ''],
            'resolution': resolution_xyzc,
        }
        tasks.append(dask.delayed(write_zarr_n5_attributes)(path, attributes))

        for downsample in range(self.downsamples + 1):
            store_path = os.path.join(path, 's%s' % downsample)
            store = zarr.N5Store(store_path)
            if downsample > 0:
                arr = downscale_array(arr)
            tasks_downsample = to_zarr(arr, store, compute=False, overwrite=True, compression='gzip')
            tasks.append(tasks_downsample)
        return tasks


def write_zarr_n5_attributes(path, attributes):
    io.makedirs(path, exist_ok=True)
    with io.fopen(io.join(path, 'attributes.json'), 'w') as attr_file:
        json.dump(attributes, attr_file, indent=4)


def calc_and_write_stats(arr, path):
    # Write statisics per channel for display purposes.  Note that distributed quantile functions
    # are only approximate.
    # The da.percentile function doesn't allow multi-dimensional arrays or using an axis parameter,
    # so a ravel is needed within a loop over channel.  The '.T' (transpose) at the end means
    # the result has the same form as:
    # quantile = np.percentile(arr, range(0, 101, 1), axis=(1,2,3))
    quantiles = da.stack(da.percentile(arr_chn.ravel(), range(0, 101, 1)) for arr_chn in arr).T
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


def zarr_to_cv(data_dir, dataset, stage, tile_size_cv, downsamples):
    reader = ZarrReader(data_dir, dataset, stage)
    data_dct, resolution_dct = reader.read_dataset()
    resolution_dct, = dask.compute(resolution_dct, scheduler='processes')
    resolution = list(resolution_dct.values())[0]
    writer_cv = CvWriter(resolution, data_dir, dataset, stage, tile_size_cv, downsamples=downsamples)
    return writer_cv.write_dataset(data_dct)


from dask.array import core as dacore  # pylint: disable=wrong-import-position, wrong-import-order


def to_zarr(arr,
            url,
            component=None,
            storage_options=None,
            overwrite=False,
            compute=True,
            return_stored=False,
            **kwargs):
    """Save array to the zarr storage format
    See https://zarr.readthedocs.io for details about the format.
    Parameters
    ----------
    arr: dask.array
        Data to store
    url: Zarr Array or str or MutableMapping
        Location of the data. A URL can include a protocol specifier like s3://
        for remote data. Can also be any MutableMapping instance, which should
        be serializable if used in multiple processes.
    component: str or None
        If the location is a zarr group rather than an array, this is the
        subcomponent that should be created/over-written.
    storage_options: dict
        Any additional parameters for the storage backend (ignored for local
        paths)
    overwrite: bool
        If given array already exists, overwrite=False will cause an error,
        where overwrite=True will replace the existing data.  Note that this
        check is done at computation time, not during graph creation.
    compute, return_stored: see ``store()``
    kwargs: passed to the ``zarr.create()`` function, e.g., compression options
    Raises
    ------
    ValueError
        If ``arr`` has unknown chunk sizes, which is not supported by Zarr.
    See Also
    --------
    dask.array.Array.compute_chunk_sizes
    """
    if np.isnan(arr.shape).any():
        raise ValueError("Saving a dask array with unknown chunk sizes is not "
                         "currently supported by Zarr.%s" % dacore.unknown_chunk_message)

    if isinstance(url, zarr.Array):
        if isinstance(url.store, (dict, zarr.DictStore)) and "distributed" in dask.config.get("scheduler", ""):
            raise RuntimeError("Cannot store into in memory Zarr Array using " "the Distributed Scheduler.")
        arr = arr.rechunk(url.chunks)
        return arr.store(url, lock=False, compute=compute, return_stored=return_stored)

    if not dacore._check_regular_chunks(arr.chunks):  # pylint: disable=protected-access
        raise ValueError("Attempt to save array to zarr with irregular "
                         "chunking, please call `arr.rechunk(...)` first.")

    storage_options = storage_options or {}

    if isinstance(url, str):
        from dask.bytes.core import get_mapper  # pylint: disable=import-outside-toplevel

        mapper = get_mapper(url, **storage_options)
    else:
        # assume the object passed is already a mapper
        mapper = url

    chunks = [c[0] for c in arr.chunks]

    # The zarr.create function has the side-effect of immediately
    # creating metadata on disk.  This may not be desired,
    # particularly if compute=False.  The caller may be creating many
    # arrays on a slow filesystem, with the desire that any I/O be
    # sharded across workers (not done serially on the originating
    # machine).  Or the caller may decide later to not to do this
    # computation, and so nothing should be written to disk.
    zarr_arr = zarr.create(
        shape=arr.shape,
        chunks=chunks,
        dtype=arr.dtype,
        store=mapper,
        path=component,
        overwrite=overwrite,
        **kwargs,
    )
    return arr.store(zarr_arr, lock=False, compute=compute, return_stored=return_stored)
