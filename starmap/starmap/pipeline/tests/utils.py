"""Common methods for pipeline tests."""
import shutil

import cloudvolume
import numpy as np

from starmap import io, io_lib, storage


def assert_shape(path, shape):
    data = storage.read_array(path)
    assert data.shape == shape, path


def assert_shape_cv(path, shape):
    if shutil.which("igneous"):
        cloudpath = "file://" + io.join(path, "viz")
        data = cloudvolume.CloudVolume(cloudpath, progress=False)
        assert data.shape == shape, path  # pylint: disable=no-member


def assert_shape_tiff(path, shape):
    data = io_lib.read_tiff(path)
    if data.dtype in (
        np.int32,
        np.int16,
        np.int64,
        np.uint64,
    ):  # not written via imagej (e.g. segmentation)
        assert data.shape == shape, path
    else:  # ImageJ tiff format strips size 1 dimension (round and z)
        assert data.shape == (shape[1], shape[3], shape[4]), path


def assert_viz_shapes(query, prefix, nchan, shape_zyx):
    shape_zmax = (1,) + shape_zyx[1:]

    suffixes = ["z_path", "viz_path", "viz_z_path", "tiff_path"]
    path_names = [f"{prefix}_{suffix}" for suffix in suffixes]
    paths = query.fetch1(*path_names)

    assert_shape(paths[0], (1, nchan) + shape_zmax)  # z_path
    assert_shape_cv(paths[1], shape_zyx[::-1] + (nchan,))  # viz_path
    assert_shape_cv(paths[2], shape_zmax[::-1] + (nchan,))  # viz_z_path
    assert_shape_tiff(paths[3], (1, nchan) + shape_zmax)  # tiff_path


def assert_viz_stats(query, prefix, nchan):
    path_names = [f"{prefix}_{suffix}" for suffix in ["viz_path", "viz_z_path"]]
    paths = query.fetch1(*path_names)
    for path in paths:
        assert_stats_path(path, nchan)


def assert_stats_path(path, nchan):
    import dask.array as da

    path_stats = io.join(path, "stats")
    bins = da.from_zarr(io.join(path_stats, "bins.zarr")).compute(
        scheduler="synchronous"
    )
    assert bins.ndim == 1, path_stats
    hist = da.from_zarr(io.join(path_stats, "hist.zarr")).compute(
        scheduler="synchronous"
    )
    assert hist.ndim == 2, path_stats
    assert hist.shape[0] == nchan, path_stats
    assert len(bins) == hist.shape[1] + 1, path_stats
