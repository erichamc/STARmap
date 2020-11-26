"""Methods to retreive and store processed datasets.

This module does not interface with the raw datasets.  See the `raw_data` module.

Processed data is stored as single xarray.Datasets in zarr format, except for the initial stitched data.
Initial stitched data is written round-by-round into zarr Storage, with an independent xarray.Dataset
per round using zarr group names 'R{round}'.

For viewing in neuroglancer, processed datasets are rewritten as CloudVolumes, with finer chunking.
"""
import logging
import os

import cloudvolume
import cloudvolume.dask
from cloudvolume.lib import Vec
import dask
import dask.array as da
import dask.dataframe as dd
from igneous import task_creation
import numpy as np
import xarray as xr

from starmap import io
from starmap import io_lib
from starmap import aws_queue

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Error occurred while access dataset storage."""


def stitch_limits(paths):
    data = [read_array(p) for p in paths]

    # Trim all rounds to be the same size in zyx to create a uniform
    # volume.  This is needed, as each round's final stitched volume
    # may have a few pixels different size in each direction.
    z_min = min(len(data_rnd.z) for data_rnd in data)
    y_min = min(len(data_rnd.y) for data_rnd in data)
    x_min = min(len(data_rnd.x) for data_rnd in data)
    return z_min, y_min, x_min


def write_imagej_tiff(data, path, **kwargs):
    """Write tiff file in imagej format."""
    if data.dtype not in (np.int32, np.uint32, np.int64, np.uint64):  # imagej does not handle this types
        kwargs['imagej'] = True
        kwargs['metadata'] = {'mode': 'composite'}
        data = data.transpose('round', 'z', 'channel', 'y', 'x')
        if hasattr(data, 'attrs') and 'resolution' in data.attrs:
            resolution = data.attrs['resolution']
            kwargs['resolution'] = (1000 / resolution[2], 1000 / resolution[1])  # x,y resolution
            kwargs['metadata']['unit'] = 'um'
            if len(data.z) != 1:
                kwargs['metadata']['spacing'] = resolution[0] / 1000
    return dask.delayed(io_lib.write_tiff)(path, data, **kwargs)


def read_rounds(paths, slices=None):
    data = [read_array(p, slices) for p in paths]
    return xr.concat(data, dim='round')


def write_array(obj, path, overwrite=False):
    mode = 'w' if overwrite else None

    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for name, coord in obj.coords.items():
        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            obj.coords[name] = obj.coords[name].compute(scheduler='synchronous')
            obj.coords[name].encoding = {}  # ** See below

    path_orig = path
    if io.is_gcs(path):
        path = io.gcs().get_mapper(path)

    # ** Issues around: https://github.com/pydata/xarray/issues/2300
    # Three things need to happen to avoid an encoding/chunking mismatch when read/write zarr:
    # - Rechunk in some nice way (above, for volume)
    # - Remove encoding from DataArray variables (above, in objs.coords.items() loop)
    # - Remove encoding from variables (next code line)
    obj.encoding = {}

    try:
        return obj.to_dataset().to_zarr(path, mode=mode, compute=False)
    except ValueError as err:
        raise ValueError('Failed attempt to write data array to zarr at path: "%s"' % path_orig) from err


def read_array(path, slices=None):
    path_orig = path
    if io.is_gcs(path):
        path = io.gcs().get_mapper(path)

    try:
        obj = xr.open_zarr(path)
    except ValueError as err:
        raise ValueError('Failed attempt to read data array from zarr at path: "%s"' % path_orig) from err

    var_names = list(obj.keys())
    assert len(var_names) == 1, 'Found more than 1 data array: %s at "%s"' % (var_names, path_orig)

    obj = obj[var_names[0]]

    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for coord_name, coord in obj.coords.items():

        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            logger.info('Computing data array coordinate: %s', coord_name)
            obj.coords[coord_name] = obj.coords[coord_name].compute(scheduler='synchronous')

        # https://github.com/pydata/xarray/issues/3476
        if coord.dtype == object and coord_name in {'encoding', 'fluorophore', 'display', 'kind'}:
            logger.info('Changing type of coordinate from object to string: %s', coord_name)
            obj.coords[coord_name] = obj.coords[coord_name].astype(str)

    if slices:
        return obj[slices]
    return obj


def write_df(df, path):
    return df.to_parquet(path, engine='pyarrow', compute=False)


def read_df(path):
    return dd.read_parquet(path)


def write_cloud_volume(data, path, layer_type, overwrite=False):
    if layer_type == 'segmentation':  # No bool or int64 segmentation layers
        # astype removes attributes!
        # https://github.com/pydata/xarray/pull/2070
        if data.dtype == np.int64:
            attrs = data.attrs
            data = data.astype(np.uint64)
            data.attrs = attrs
        elif data.dtype == np.bool:
            attrs = data.attrs
            data = data.astype(np.uint8)
            data.attrs = attrs

    # The round and channel dimensions may have been squeezed out, e.g. in segmentation
    # volumes that do not have round/channel.  But the original round/channel they are
    # derived from are present and can be expanded.
    possible_scalar_dims = ['round', 'channel']
    for dim in possible_scalar_dims:
        if not data.coords[dim].shape:
            data = data.expand_dims(dim)

    tasks = []
    for rnd in np.unique(data.coords['round']):
        path_rnd = io.join(path, f'{rnd}')
        counts = data.sel(round=rnd)
        tasks.append(_write_cloud_volume_round_and_downsample(counts, path_rnd, layer_type, overwrite))
    return tasks


def _write_cloud_volume_round_and_downsample(arr, path, layer_type, overwrite):
    if overwrite and io.exists(path):
        io.rmtree(path, ignore_errors=False)

    tasks = []

    if layer_type == 'image':
        path_stats = io.join(path, 'stats')
        tasks.extend(write_stats(arr, path_stats))

    path_cv = io.join(path, 'viz')
    path_cv_downsample = io.join(path, 'cv')
    io.makedirs(path_cv)
    io.makedirs(path_cv_downsample)

    arr = arr.chunk({'channel': -1, 'z': 64, 'y': 512, 'x': 512})

    if io.is_local(path_cv):
        path_cv = 'file://' + path_cv
        path_cv_downsample = 'file://' + path_cv_downsample

    task_write = _write_cloud_volume_round(arr, path_cv, layer_type, compress=False)
    tasks.append(task_write)

    if 'SQS_QUEUE' in os.environ:
        downsample_fn = downsample_cloud_volume
    else:
        downsample_fn = downsample_cloud_volume_locally
    task_downsample = dask.delayed(downsample_fn)(path_cv, path_cv_downsample, dep_task=task_write)
    tasks.append(task_downsample)
    return tasks


def write_stats(arr, path):
    if arr.dtype not in [np.uint16, np.int16]:
        raise ValueError('Not implemented for dtype %s' % arr.dtype)
    bins = list(range(65536 + 1))  # +1 for upper edge of bin
    hist = da.stack([da.histogram(arr_chn, bins=bins)[0] for arr_chn in arr]).rechunk(-1)
    task_hist = to_zarr(hist, io.join(path, 'hist.zarr'), compute=False)
    task_bins = to_zarr(da.asarray(bins), io.join(path, 'bins.zarr'), compute=False)
    return [task_hist, task_bins]


# compress=None means default compression of (gzip)
def _write_cloud_volume_round(arr, path, layer_type, compress=None):
    assert arr.dims == ('channel', 'z', 'y', 'x')

    resolution = arr.attrs['resolution']
    processing = arr.attrs.get('processing', ['_write_cloud_volume_round'])

    return to_cloudvolume(arr.T,
                          path,
                          resolution=np.flip(resolution),
                          layer_type=layer_type,
                          compute=False,
                          processing=processing,
                          compress=compress)


def downsample_cloud_volume(src, dst, **kwargs):  # pylint: disable=unused-argument
    """Submit tasks to AWS SQS queue to start downsampling jobs.

    `kwargs` is not used.   It is there to allow code to force this to be a dependency
    of a dask task which is storing the data in the cloudvolume.ls
    """
    tqueue = aws_queue.create()
    tq_tasks = create_igneous_tasks(src, dst)
    tqueue.insert(tq_tasks)


def downsample_cloud_volume_locally(src, dst, **kwargs):  # pylint: disable=unused-argument
    """Run cloud-volume downsampling."""
    tasks = create_igneous_tasks(src, dst, compress=False)
    for task in tasks:
        task.execute()


def create_igneous_tasks(src, dst, compress=True):
    # log2(2048/128)=4 xy downsamples
    return task_creation.create_transfer_tasks(src,
                                               dst,
                                               chunk_size=(128, 128, 16),
                                               shape=Vec(2048, 2048, 64),
                                               compress=compress)


def to_cloudvolume(arr,
                   cloudpath,
                   resolution=(1, 1, 1),
                   voxel_offset=(0, 0, 0),
                   layer_type=None,
                   encoding='raw',
                   compute=True,
                   return_stored=False,
                   processing=None,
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

    chunk_size = tuple(c[0] for c in arr.chunks)

    if arr.ndim == 3:
        num_channels = 1
    elif arr.ndim == 4:
        num_channels = arr.shape[-1]
        chunk_size = chunk_size[:3]
    else:
        raise ValueError('CloudVolume only supports 3 or 4 dimensions.  Array has %d.' % arr.ndim)

    channel_names = arr['display'].values.tolist()
    if len(channel_names) != num_channels:
        raise StorageError('CloudVolume #channels (%d) does not match channel names: %s' %
                           (num_channels, channel_names))

    info = cloudvolume.CloudVolume.create_new_info(num_channels,
                                                   layer_type,
                                                   arr.dtype.name,
                                                   encoding,
                                                   resolution,
                                                   voxel_offset,
                                                   arr.shape[:3],
                                                   chunk_size=chunk_size)
    info['metadata'] = {'channel_names': channel_names}

    vol = cloudvolume.CloudVolume(cloudpath, info=info, progress=False, **kwargs)

    vol.commit_info()  # pylint: disable=no-member

    if not processing:
        vol.provenance.processing.extend(processing)  # pylint: disable=no-member
    vol.provenance.processing.append({'method': 'starmap.storage.to_cloudvolume'})  # pylint: disable=no-member
    vol.commit_provenance()  # pylint: disable=no-member
    return arr.data.store(vol, lock=False, compute=compute, return_stored=return_stored)


def read_cloud_volume(path, rnd, subdir='viz', **kwargs):
    cloudpath = io.join(path, str(rnd), subdir)
    if io.is_local(path):
        cloudpath = 'file://' + cloudpath
    return cloudvolume.CloudVolume(cloudpath, progress=False, **kwargs)


# Modified version of main library function to avoid the delayed create.
# https://github.com/dask/dask/blob/c7ee8f74fb47b61725d22c79410c3a514bf17414/dask/array/core.py

unknown_chunk_message = ("\n\n"
                         "A possible solution: "
                         "https://docs.dask.org/en/latest/array-chunks.html#unknown-chunks\n"
                         "Summary: to compute chunks sizes, use\n\n"
                         "   x.compute_chunk_sizes()  # for Dask Array `x`\n"
                         "   ddf.to_dask_array(lengths=True)  # for Dask DataFrame `ddf`")


def to_zarr(
    arr,
    url,
    component=None,
    storage_options=None,
    overwrite=False,
    compute=True,
    return_stored=False,
    **kwargs,
):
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
    import zarr

    if np.isnan(arr.shape).any():
        raise ValueError("Saving a dask array with unknown chunk sizes is not "
                         "currently supported by Zarr.%s" % unknown_chunk_message)

    if isinstance(url, zarr.Array):
        store = url
        if isinstance(store.store, (dict, zarr.DictStore)) and "distributed" in dask.config.get("scheduler", ""):
            raise RuntimeError("Cannot store into in memory Zarr Array using " "the Distributed Scheduler.")
        arr = arr.rechunk(store.chunks)
        return arr.store(store, lock=False, compute=compute, return_stored=return_stored)

    if not da.core._check_regular_chunks(arr.chunks):  # pylint: disable=protected-access
        raise ValueError("Attempt to save array to zarr with irregular "
                         "chunking, please call `arr.rechunk(...)` first.")

    storage_options = storage_options or {}

    if isinstance(url, str):
        from dask.bytes.core import get_mapper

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
    store = zarr.create(
        shape=arr.shape,
        chunks=chunks,
        dtype=arr.dtype,
        store=mapper,
        path=component,
        overwrite=overwrite,
        **kwargs,
    )
    return arr.store(store, lock=False, compute=compute, return_stored=return_stored)
