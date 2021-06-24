"""Methods to write chunked datasets for viz with optional downsampled pyramids."""
import logging
import os
import shutil
import tempfile

import dask
import dask.array as da
import numpy as np
import tensorstore as ts

from starmap import command, io

logger = logging.getLogger(__name__)


class VisualizationError(Exception):
    """Error occurred while creating visualization dataset."""


def write_cloud_volume(
    arr, resolution, path, layer_type, overwrite=False, chunk_shape_zyx=(64, 64, 64)
):
    # The cloudvolumes are all assumed to be 4-d.  Segmentation volumes are 3-d and
    # need to be expanded to a singleton channel dimension.
    if arr.ndim == 3:
        arr = arr[None]  # Add in channel dimension
    elif arr.ndim != 4:
        raise VisualizationError("Cannot store arrays with dims: %s" % arr.ndim)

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
            logger.warning("Changing viz volume from %s to %s", arr.dtype, new_dtype)
            arr = arr.astype(new_dtype)

    task_write = _write_cloud_volume(
        arr, resolution, path, layer_type, overwrite, chunk_shape_zyx
    )

    task_stats = None
    if layer_type == "image":
        path_hist = io.join(path, "hist.zarr")
        task_stats = write_hist(arr, path_hist)

    task_downsample = None
    if not shutil.which("igneous"):
        logging.info("No igneous installation found; skipping downsampling")
    else:
        logging.info("Igneous installation found; performing downsampling")
        queue = os.environ.get("SQS_URL")
        if queue:
            try:
                aws_access_key_id = os.environ["AWS_ACCESS_KEY_ID"]
                aws_secret_access_key = os.environ["AWS_SECRET_ACCESS_KEY"]
            except KeyError as err:
                raise KeyError("Must supply AWS credentials if using SQS_URL") from err
            task_downsample = dask.delayed(igneous_downsample)(
                path,
                queue,
                aws_access_key_id,
                aws_secret_access_key,
                dep_task=task_write,
            )
        else:
            task_downsample = dask.delayed(igneous_local)(path, dep_task=task_write)
    return (task_write, task_stats, task_downsample)


def write_hist(arr, path_hist):
    if arr.dtype.name not in {"uint8", "int8", "uint16", "int16"}:
        raise ValueError("Not implemented for dtype %s" % arr.dtype)
    bins = np.arange(65536 + 1)  # +1 for upper edge of bin
    hist = da.stack([da.histogram(arr_chn, bins=bins)[0] for arr_chn in arr])
    return hist.rechunk(-1).to_zarr(path_hist, compute=False)


def _write_cloud_volume(arr, resolution, path, layer_type, overwrite, chunk_shape_zyx):
    if not da.core._check_regular_chunks(arr.chunks):
        raise ValueError(
            "Attempt to save array with irregular "
            "chunking, please call `arr.rechunk(...)` first."
        )

    chunk_shape = np.flip(chunk_shape_zyx)
    arr = arr.T

    dataset = ts_dataset(arr, path, layer_type, resolution, overwrite, chunk_shape)
    return arr.store(dataset, lock=False, compute=False)


def ts_dataset(arr, path, layer_type, resolution, overwrite, chunk_shape):
    vol_shape = arr.shape[:3]

    # delete_existing parameter is not supported on GCS, so ourselves.
    if overwrite and io.exists(path):
        io.rmtree(path, ignore_errors=True)

    shard_shape = arr.chunksize[:3]
    num_channels = arr.shape[3]

    # For bit calculations, see discussion at:
    # https://github.com/google/tensorstore/issues/13
    minishard_bits = 0  # We use 1 minishard per shard
    shard_bits = index_bits(vol_shape, shard_shape)
    chunk_bits = index_bits(vol_shape, chunk_shape)
    preshift_bits = np.maximum(0, chunk_bits - shard_bits - minishard_bits)

    spec = {
        "driver": "neuroglancer_precomputed",
        "multiscale_metadata": {
            "type": layer_type,
            "data_type": arr.dtype.name,
            "num_channels": num_channels,
        },
        "scale_metadata": {
            "size": vol_shape,
            "chunk_size": chunk_shape,
            "resolution": resolution,
            "encoding": "raw",
            "sharding": {
                "@type": "neuroglancer_uint64_sharded_v1",
                "preshift_bits": preshift_bits,
                "hash": "identity",
                "minishard_bits": minishard_bits,
                "shard_bits": shard_bits,
                "minishard_index_encoding": "raw",
                "data_encoding": "raw",
            },
        },
        "create": True,
        "delete_existing": False,
    }

    if io.is_gcs(path):
        bucket, bucket_path = io.split_gcs(path)
        spec["kvstore"] = {"driver": "gcs", "bucket": bucket}
        spec["path"] = bucket_path
    else:
        spec["kvstore"] = {"driver": "file", "path": path}

    print(spec)

    return ts.open(spec).result()


def index_bits(big, small):
    ratio = np.asarray(big) / np.asarray(small)
    ratio = np.maximum(1, ratio)  # In case small > big.
    ratio_bits = np.ceil(np.log2(ratio)).astype(int)
    return np.sum(ratio_bits)


def igneous_downsample(
    src, queue, aws_access_key_id=None, aws_secret_access_key=None, **kwargs
):
    """Submit tasks for downsampling jobs.

    `kwargs` is not used.   It is there to allow code to force this to be a dependency
    of a dask task which is storing the original data.
    """
    env = None
    if aws_access_key_id is not None and aws_secret_access_key is not None:
        aws_env = {
            "AWS_ACCESS_KEY_ID": aws_access_key_id,
            "AWS_SECRET_ACCESS_KEY": aws_secret_access_key,
        }
        env = {**os.environ, **aws_env}
    if io.is_local(src):
        src = f"file://{src}"
    command.execute(
        [
            "igneous",
            "downsample",
            src,
            "--queue",
            queue,
            "--volumetric",
            "--fill-missing",
        ],
        env=env,
    )


def igneous_local(src, **kwargs):
    """Run igneous using local filequeue.

    `kwargs` is not used.   It is there to allow code to force this to be a dependency
    of a dask task which is storing the original data.
    """
    with tempfile.TemporaryDirectory(dir="/workdir") as queue:
        igneous_downsample(src, queue)
        command.execute(["igneous", "execute", "--min-sec", "0.1", queue])
