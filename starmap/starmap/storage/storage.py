"""Methods to retreive and store processed datasets.

This module does not interface with the raw datasets.  See the `raw_data` module.

Processed data is stored as single xarray.Datasets in zarr format, except for the initial stitched data.
Initial stitched data is written round-by-round into zarr Storage, with an independent xarray.Dataset
per round using zarr group names 'R{round}'.
"""
import logging

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import xarray as xr

from starmap import io, io_lib

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Error occurred while access dataset storage."""


def write_imagej_tiff(data, path, **kwargs):
    """Write tiff file in imagej format."""
    # imagej does not handle this types
    if data.dtype not in (np.int32, np.uint32, np.int64, np.uint64):
        kwargs["imagej"] = True
        kwargs["metadata"] = {"mode": "composite"}
        data = data.transpose("round", "z", "channel", "y", "x")
        if hasattr(data, "attrs") and "resolution" in data.attrs:
            resolution = data.attrs["resolution"]
            kwargs["resolution"] = (
                1000 / resolution[2],
                1000 / resolution[1],
            )  # x,y resolution
            kwargs["metadata"]["unit"] = "um"
            if len(data.z) != 1:
                kwargs["metadata"]["spacing"] = resolution[0] / 1000
    return dask.delayed(io_lib.write_tiff)(path, data, **kwargs)


def read_rounds(paths, selection=None):
    if selection is not None:
        data = [read_array(p).sel(selection) for p in paths]
    else:
        data = [read_array(p) for p in paths]
    return xr.concat(data, "round", join="inner")


def write_array(obj, path, overwrite=False):
    mode = "w" if overwrite else None

    if overwrite:
        # This is faster than relying on mode="w" below
        io.rmtree(path, ignore_errors=False)

    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for name, coord in obj.coords.items():
        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            obj.coords[name] = obj.coords[name].compute(scheduler="synchronous")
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
        raise ValueError(
            'Failed attempt to write data array to zarr at path: "%s"' % path_orig
        ) from err


def read_array(path):
    path_orig = path
    if io.is_gcs(path):
        path = io.gcs().get_mapper(path)

    try:
        obj = xr.open_zarr(path)
    except ValueError as err:
        raise ValueError(
            'Failed attempt to read data array from zarr at path: "%s"' % path_orig
        ) from err

    var_names = list(obj.keys())
    assert len(var_names) == 1, 'Found more than 1 data array: %s at "%s"' % (
        var_names,
        path_orig,
    )

    obj = obj[var_names[0]]

    # TODO: Once downstream code handles the dask-ification of coordinates, this can be removed.
    # https://github.com/pydata/xarray/issues/4084
    for coord_name, coord in obj.coords.items():

        if isinstance(coord.data, da.Array):
            # Do a small calculation on coordinates (which we know are small) to make downstream code happy.
            logger.info("Computing data array coordinate: %s", coord_name)
            obj.coords[coord_name] = obj.coords[coord_name].compute(
                scheduler="synchronous"
            )

        # https://github.com/pydata/xarray/issues/3476
        if coord.dtype == object and coord_name in {"encoding", "fluorophore"}:
            logger.info(
                "Changing type of coordinate from object to string: %s", coord_name
            )
            obj.coords[coord_name] = obj.coords[coord_name].astype(str)

    return obj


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
