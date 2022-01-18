"""Methods to retreive and store processed datasets.

This module does not interface with the raw datasets.  See the `raw_data` module.

Processed data is stored in zarr format, except for the initial stitched data.
"""
import logging

import dask
import dask.array as da
import dask.dataframe as dd
import pandas as pd

from starmap.utils import io_lib

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Error occurred while access dataset storage."""


def write_imagej_tiff(data, path, resolution=None, **kwargs):
    """Write tiff file in imagej format."""
    # imagej does not handle these types
    if data.dtype.name not in {"int32", "uint32", "int64", "uint64"}:
        if data.ndim not in {3, 4}:
            raise StorageError("ImageJ TIFF not implemented with dims %s" % data.ndim)
        kwargs["imagej"] = True
        kwargs["metadata"] = {"mode": "composite"}
        if data.ndim == 4:
            # ImageJ needs z, channel, y, x
            data = data.swapaxes(0, 1)
        kwargs["metadata"]["unit"] = "um"
        if resolution:
            kwargs["resolution"] = (1000 / resolution[2], 1000 / resolution[1])
            if data.ndim == 4:
                kwargs["metadata"]["spacing"] = resolution[0] / 1000
    return dask.delayed(io_lib.write_tiff)(path, data, **kwargs)


def read_rounds(paths):
    return da.stack([read_array(p) for p in paths])


def write_array(arr, path, regions=None, overwrite=False):
    if regions is None:
        return arr.to_zarr(path, overwrite=overwrite, compute=False)

    import zarr

    mapper = da.core.get_mapper(path)
    chunks = [c[0] for c in arr.chunks]
    z = zarr.create(
        shape=arr.shape,
        chunks=chunks,
        dtype=arr.dtype,
        store=mapper,
        path=None,  # Path within zarr group
        overwrite=overwrite,
    )
    return [
        da.core.store(arr[r], z, regions=[r], lock=False, compute=False)
        for r in regions
    ]


def read_array(path):
    return da.from_zarr(path)


def write_df(df, path, **kwargs):
    return df.to_parquet(path, engine="pyarrow", compute=False, **kwargs)


def read_df(path):
    return dd.read_parquet(path)


def pd_to_bytes(obj):
    import io as _io

    buffer = _io.BytesIO()
    obj.to_pickle(buffer, compression="gzip")
    return buffer.getvalue()


def bytes_to_pd(value):
    import io as _io

    return pd.read_pickle(_io.BytesIO(value), compression="gzip")
