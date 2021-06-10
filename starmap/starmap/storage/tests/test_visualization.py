import shutil

import dask
import dask.array as da
import numpy as np
import pytest
import tensorstore as ts
import xarray as xr

from starmap import storage


@pytest.mark.parametrize(
    "shape, layer_type, dtype, cshape, expected_dtype, expected_mips",
    [
        ((1, 3, 8, 16, 16), "segmentation", np.int16, (8, 8, 8), np.uint16, None),
        ((1, 3, 8, 16, 16), "segmentation", np.int32, (8, 8, 8), np.uint32, None),
        ((1, 3, 8, 16, 16), "segmentation", np.int64, (8, 8, 8), np.uint64, None),
        ((1, 3, 128, 128, 128), "image", np.uint16, (64, 64, 64), np.uint16, None),
        ((1, 3, 128, 256, 256), "image", np.uint16, (64, 64, 64), np.uint16, [1]),
    ],
)
def test_write_cloud_volume(
    tmp_path,
    shape,
    layer_type,
    dtype,
    cshape,
    expected_dtype,
    expected_mips,
):
    path = str(tmp_path)
    data = da.arange(np.prod(shape), dtype=dtype).reshape(shape)
    dims = ["round", "channel", "z", "y", "x"]
    coords = {dim: range(s) for dim, s in zip(dims, data.shape)}
    coords["encoding"] = (("round", "channel"), [[None, "re0c1", "combinatorial"]])
    coords["fluorophore"] = (("round", "channel"), [["fr0c0", "fr0c1", "fr0c2"]])
    attrs = {"resolution": [1, 1, 1]}
    data = xr.DataArray(data, dims=dims, coords=coords, attrs=attrs)
    tasks = storage.write_cloud_volume(data, path, layer_type, chunk_shape_zyx=cshape)
    dask.compute(tasks)

    expected_shape = shape[1:][::-1]

    result = read_scale(path, 0)
    assert result.dtype == expected_dtype
    assert result.shape == expected_shape

    if expected_mips is not None and shutil.which("igneous"):
        for mip in expected_mips:
            read_scale(path, mip)


def read_scale(path, scale_index):
    spec = {
        "driver": "neuroglancer_precomputed",
        "kvstore": {"driver": "file", "path": path},
        "scale_index": scale_index,
    }
    return ts.open(spec).result().read().result()
