"""Methods to write cloud-volume datasets with optional downsampled pyramids."""
import logging
import os
import shutil
import tempfile

import cloudvolume
import cloudvolume.dask
import dask
import dask.array as da
import numpy as np

from starmap import command, io

logger = logging.getLogger(__name__)


class VisualizationError(Exception):
    """Error occurred while creating visualization dataset."""


def write_cloud_volume(arr, path, layer_type, overwrite=False):
    assert len(arr["round"]) == 1, "Only single-round data arrays can be cloud volumes"
    arr = arr.squeeze("round")

    if layer_type == "segmentation":  # No bool or signed int segmentation layers
        dtype_conversion = {
            "int64": "uint64",
            "int32": "uint32",
            "int16": "uint16",
            "bool": "uint8",
        }
        new_dtype = dtype_conversion.get(arr.dtype.name)
        if new_dtype:
            new_dtype = np.dtype(new_dtype)
            logger.warning("Changing cloudvolume from %s to %s", arr.dtype, new_dtype)
            arr = arr.astype(new_dtype)

    if overwrite and io.exists(path):
        io.rmtree(path, ignore_errors=False)

    tasks = []

    if layer_type == "image":
        path_stats = io.join(path, "stats")
        tasks.extend(write_stats(arr, path_stats))

    path_cv = io.join(path, "viz")
    path_cv_downsample = io.join(path, "cv")
    io.makedirs(path_cv)
    io.makedirs(path_cv_downsample)

    arr = arr.chunk({"channel": -1, "z": 64, "y": 512, "x": 512})

    if io.is_local(path_cv):
        path_cv = "file://" + path_cv
        path_cv_downsample = "file://" + path_cv_downsample

    task_write = _write_cloud_volume_round(arr, path_cv, layer_type, compress=False)
    tasks.append(task_write)

    if not shutil.which("igneous"):
        logging.info("No igneous installation found; skipping cloudvolume downsampling")
    else:
        logging.info("Igneous installation found; performing cloudvolume downsampling")
        queue = os.environ.get("SQS_URL")
        if queue:
            task_downsample = dask.delayed(igneous_xfer)(
                path_cv, path_cv_downsample, queue, dep_task=task_write
            )
        else:
            task_downsample = dask.delayed(igneous_local)(
                path_cv, path_cv_downsample, dep_task=task_write
            )
        tasks.append(task_downsample)
    return tasks


def write_stats(arr, path):
    if arr.dtype not in [np.uint16, np.int16]:
        raise ValueError("Not implemented for dtype %s" % arr.dtype)
    bins = list(range(65536 + 1))  # +1 for upper edge of bin
    hist = da.stack([da.histogram(arr_chn, bins=bins)[0] for arr_chn in arr]).rechunk(
        -1
    )
    task_hist = to_zarr(hist, io.join(path, "hist.zarr"), compute=False)
    task_bins = to_zarr(da.asarray(bins), io.join(path, "bins.zarr"), compute=False)
    return [task_hist, task_bins]


# compress=None means default compression of (gzip)
def _write_cloud_volume_round(arr, path, layer_type, compress=None):
    assert arr.dims == ("channel", "z", "y", "x")

    resolution = arr.attrs["resolution"]
    processing = arr.attrs.get("processing", ["_write_cloud_volume_round"])

    return to_cloudvolume(
        arr.T,
        path,
        resolution=np.flip(resolution),
        layer_type=layer_type,
        compute=False,
        processing=processing,
        compress=compress,
    )


def igneous_xfer(src, dst, queue, **kwargs):
    """Submit tasks for transfer/downsampling jobs.

    `kwargs` is not used.   It is there to allow code to force this to be a dependency
    of a dask task which is storing the data in the cloudvolume.ls
    """
    command.execute(
        [
            "igneous",
            "xfer",
            src,
            dst,
            "--queue",
            queue,
            "--chunk-size",
            "64,64,64",
            "--shape",
            "2048,2048,64",
        ]
    )


def igneous_local(src, dst, **kwargs):
    """Run cloud-volume downsampling using local filequeue.

    `kwargs` is not used.   It is there to allow code to force this to be a dependency
    of a dask task which is storing the data in the cloudvolume.ls
    """
    with tempfile.TemporaryDirectory(dir="/workdir") as queue:
        igneous_xfer(src, dst, queue)
        command.execute(["igneous", "execute", "--min-sec", "0.1", queue])


def to_cloudvolume(
    arr,
    cloudpath,
    resolution=(1, 1, 1),
    voxel_offset=(0, 0, 0),
    layer_type=None,
    encoding="raw",
    compute=True,
    return_stored=False,
    processing=None,
    **kwargs,
):
    if not da.core._check_regular_chunks(arr.chunks):
        raise ValueError(
            "Attempt to save array to cloudvolume with irregular "
            "chunking, please call `arr.rechunk(...)` first."
        )

    if not layer_type:
        if arr.dtype in (np.bool, np.uint32, np.uint64, np.uint16):
            layer_type = "segmentation"
        elif np.issubdtype(arr.dtype, np.integer) or np.issubdtype(
            arr.dtype, np.floating
        ):
            layer_type = "image"
        else:
            raise ValueError("Unsupported layer_type for CloudVolume: %s" % layer_type)

    chunk_size = tuple(c[0] for c in arr.chunks)

    if arr.ndim == 3:
        num_channels = 1
    elif arr.ndim == 4:
        num_channels = arr.shape[-1]
        chunk_size = chunk_size[:3]
    else:
        raise ValueError(
            "CloudVolume only supports 3 or 4 dimensions.  Array has %d." % arr.ndim
        )

    def chname(encoding, fluorophore):
        if encoding is None:
            return fluorophore
        if encoding == "combinatorial":
            return f"{fluorophore}_combinatorial"
        return encoding

    channel_names = [
        chname(e, f) for e, f in zip(arr["encoding"].values, arr["fluorophore"].values)
    ]
    if len(channel_names) != num_channels:
        raise VisualizationError(
            "CloudVolume #channels (%d) does not match channel names: %s"
            % (num_channels, channel_names)
        )

    info = cloudvolume.CloudVolume.create_new_info(
        num_channels,
        layer_type,
        arr.dtype.name,
        encoding,
        resolution,
        voxel_offset,
        arr.shape[:3],
        chunk_size=chunk_size,
    )
    info["metadata"] = {"channel_names": channel_names}

    vol = cloudvolume.CloudVolume(cloudpath, info=info, progress=False, **kwargs)

    vol.commit_info()

    if not processing:
        vol.provenance.processing.extend(processing)
    vol.provenance.processing.append({"method": "starmap.storage.to_cloudvolume"})
    vol.commit_provenance()
    return arr.data.store(vol, lock=False, compute=compute, return_stored=return_stored)


# Modified version of main library function to avoid the delayed create.
# https://github.com/dask/dask/blob/c7ee8f74fb47b61725d22c79410c3a514bf17414/dask/array/core.py

unknown_chunk_message = (
    "\n\n"
    "A possible solution: "
    "https://docs.dask.org/en/latest/array-chunks.html#unknown-chunks\n"
    "Summary: to compute chunks sizes, use\n\n"
    "   x.compute_chunk_sizes()  # for Dask Array `x`\n"
    "   ddf.to_dask_array(lengths=True)  # for Dask DataFrame `ddf`"
)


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
        raise ValueError(
            "Saving a dask array with unknown chunk sizes is not "
            "currently supported by Zarr.%s" % unknown_chunk_message
        )

    if isinstance(url, zarr.Array):
        z = url
        if isinstance(
            z.store, (dict, zarr.DictStore)
        ) and "distributed" in dask.config.get("scheduler", ""):
            raise RuntimeError(
                "Cannot store into in memory Zarr Array using "
                "the Distributed Scheduler."
            )
        arr = arr.rechunk(z.chunks)
        return arr.store(z, lock=False, compute=compute, return_stored=return_stored)

    if not da.core._check_regular_chunks(arr.chunks):
        raise ValueError(
            "Attempt to save array to zarr with irregular "
            "chunking, please call `arr.rechunk(...)` first."
        )

    storage_options = storage_options or {}

    if isinstance(url, str):
        from fsspec import get_mapper

        mapper = get_mapper(url, **storage_options)
    else:
        # assume the object passed is already a mapper
        mapper = url

    chunks = [c[0] for c in arr.chunks]

    z = zarr.create(
        shape=arr.shape,
        chunks=chunks,
        dtype=arr.dtype,
        store=mapper,
        path=component,
        overwrite=overwrite,
        **kwargs,
    )
    return arr.store(z, lock=False, compute=compute, return_stored=return_stored)
