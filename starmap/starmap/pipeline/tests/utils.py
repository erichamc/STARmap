"""Common methods for pipeline tests."""
import dask.array as da
import tensorstore as ts

from starmap import io, io_lib, storage


def assert_shape(path, shape):
    data = storage.read_array(path)
    assert data.shape == shape, path


def assert_shape_cv(path, shape):
    if len(shape) == 3:
        shape = (1,) + shape  # CV stored with singleton channels
    shape = shape[::-1]  # CV stores dimensions reversed
    spec = {
        "driver": "neuroglancer_precomputed",
        "kvstore": {"driver": "file", "path": path},
    }
    ds = ts.open(spec).result()
    # Shape is reversed in cloudvolumes.
    assert ds.shape == shape, path


# stitch is uint16 and drops the singleton
# segmentation is uint32 and keeps the singleton
def assert_shape_tiff(path, shape):
    data = io_lib.read_tiff(path)
    if data.dtype.name not in {"int32", "uint32", "int64", "uint64"}:
        shape = tuple(s for s in shape if s != 1)
    assert data.shape == shape, path


def assert_viz_shapes(query, prefix, shape):
    if len(shape) == 3:
        shape_zmax = (1,) + shape[1:]
    elif len(shape) == 4:
        shape_zmax = tuple((shape[0], 1, shape[2], shape[3]))

    suffixes = ["z_path", "viz_path", "viz_z_path", "tiff_path"]
    path_names = [f"{prefix}_{suffix}" for suffix in suffixes]
    paths = query.fetch1(*path_names)

    assert_shape(paths[0], shape_zmax)  # z_path
    assert_shape_cv(paths[1], shape)  # viz_path
    assert_shape_cv(paths[2], shape_zmax)  # viz_z_path
    assert_shape_tiff(paths[3], shape_zmax)  # tiff_path


def assert_viz_stats(query, prefix, nchan):
    path_names = [f"{prefix}_{suffix}" for suffix in ["viz_path", "viz_z_path"]]
    paths = query.fetch1(*path_names)
    for path in paths:
        assert_stats_path(path, nchan)


def assert_stats_path(path, nchan):
    path_hist = io.join(path, "hist.zarr")
    hist = da.from_zarr(path_hist).compute(scheduler="synchronous")
    assert hist.ndim == 2, path_hist
    assert hist.shape[0] == nchan, path_hist
