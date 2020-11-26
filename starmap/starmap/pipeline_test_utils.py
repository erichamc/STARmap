"""Common methods for pipeline tests."""
import numpy as np

from starmap import io
from starmap import io_lib
from starmap import storage


def assert_shape(path, shape):
    data = storage.read_array(path)
    assert data.shape == shape, path


def assert_shape_cv(path, rnd, shape):
    data = storage.read_cloud_volume(path, rnd)
    assert data.shape == shape, path  # pylint: disable=no-member


def assert_shape_tiff(path, shape):
    data = io_lib.read_tiff(path)
    if data.dtype in (np.int32, np.int16, np.int64, np.uint64):  # not written via imagej (e.g. segmentation)
        assert data.shape == shape, path
    else:  # ImageJ tiff format strips size 1 dimension (round and z)
        assert data.shape == (shape[1], shape[3], shape[4]), path


def assert_all_shapes(query, prefix, rnd, nchan, shape_zyx, skip_orig=False):
    shape_zmax = (1, ) + shape_zyx[1:]

    suffixes = ['z_path', 'viz_path', 'viz_z_path', 'tiff_path']
    if not skip_orig:
        suffixes.append('path')
    path_names = [f'{prefix}_{suffix}' for suffix in suffixes]
    paths = query.fetch1(*path_names)

    assert_shape(paths[0], (1, nchan) + shape_zmax)  # z_path
    assert_shape_cv(paths[1], rnd, shape_zyx[::-1] + (nchan, ))  # viz_path
    assert_shape_cv(paths[2], rnd, shape_zmax[::-1] + (nchan, ))  # viz_z_path
    assert_shape_tiff(paths[3], (1, nchan) + shape_zmax)  # tiff_path
    if not skip_orig:
        assert_shape(paths[4], (1, nchan) + shape_zyx)  # path


def assert_all_stats(query, prefix, rnd, nchan):
    path_names = [f'{prefix}_{suffix}' for suffix in ['viz_path', 'viz_z_path']]
    paths = query.fetch1(*path_names)
    for path in paths:
        assert_stats_path(path, rnd, nchan)


def assert_stats_path(path, rnd, nchan):
    import dask.array as da
    path_stats = io.join(path, str(rnd), 'stats')
    bins = da.from_zarr(io.join(path_stats, 'bins.zarr')).compute(scheduler='synchronous')
    assert bins.ndim == 1, path_stats
    hist = da.from_zarr(io.join(path_stats, 'hist.zarr')).compute(scheduler='synchronous')
    assert hist.ndim == 2, path_stats
    assert hist.shape[0] == nchan, path_stats
    assert len(bins) == hist.shape[1] + 1, path_stats
