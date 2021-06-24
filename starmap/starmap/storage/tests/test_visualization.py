import shutil

import dask
import dask.array as da
import numpy as np
import pytest
import tensorstore as ts

from starmap import storage
from starmap.storage import visualization


@pytest.mark.parametrize(
    "shape, layer_type, dtype, cshape, expected_dtype, expected_mips",
    [
        ((3, 8, 16, 16), "segmentation", np.int16, (8, 8, 8), np.uint16, None),
        ((3, 8, 16, 16), "segmentation", np.int32, (8, 8, 8), np.uint32, None),
        ((3, 8, 16, 16), "segmentation", np.int64, (8, 8, 8), np.uint64, None),
        ((3, 128, 128, 128), "image", np.uint16, (64, 64, 64), np.uint16, None),
        ((3, 128, 256, 256), "image", np.uint16, (64, 64, 64), np.uint16, [1]),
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
    resolution = (100, 100, 100)
    tasks = storage.write_cloud_volume(
        data, resolution, path, layer_type, chunk_shape_zyx=cshape
    )
    dask.compute(tasks)

    expected_shape = shape[::-1]

    result = read_scale(path, 0)
    assert result.dtype == expected_dtype
    assert result.shape == expected_shape

    if expected_mips is not None and shutil.which("igneous"):
        for mip in expected_mips:
            read_scale(path, mip)


@pytest.mark.skip(reason="Needs acccess to specific GCS bucket")
def test_gcs_ts_dataset():
    arr = da.ones((64, 64, 64, 1), dtype=np.uint16)
    path = "gs://starmap-dev/test_gcs_ts_dataset"
    visualization.ts_dataset(arr, path, "image", (1, 1, 1), True, (64, 64, 64))


def read_scale(path, scale_index):
    spec = {
        "driver": "neuroglancer_precomputed",
        "kvstore": {"driver": "file", "path": path},
        "scale_index": scale_index,
    }
    return ts.open(spec).result().read().result()
