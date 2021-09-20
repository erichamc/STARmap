"""Common methods for pipeline tests."""
import tensorstore as ts

from starmap import storage
from starmap.utils import io_lib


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


def assert_stats(hist, nchan):
    assert hist.ndim == 2
    assert hist.shape[0] == nchan


def assert_viz(query, prefix, shape, nchan=None):
    if len(shape) == 3:
        shape_zmax = (1,) + shape[1:]
    elif len(shape) == 4:
        shape_zmax = tuple((shape[0], 1, shape[2], shape[3]))

    suffixes = [
        "z_path",
        "tiff_path",
        "viz_path",
        "viz_z_path",
    ]
    attrs = [f"{prefix}_{suffix}" for suffix in suffixes]
    data = query.fetch1(*attrs)

    assert_shape(data[0], shape_zmax)  # z_path
    assert_shape_tiff(data[1], shape_zmax)  # tiff_path
    assert_shape_cv(data[2], shape)  # viz_path
    assert_shape_cv(data[3], shape_zmax)  # viz_z_path

    if nchan is not None:
        attrs = [f"{prefix}_{suffix}" for suffix in ["viz_hist", "viz_z_hist"]]
        data = query.fetch1(*attrs)
        assert_stats(data[0], nchan)  # viz_hist
        assert_stats(data[1], nchan)  # viz_z_hist
