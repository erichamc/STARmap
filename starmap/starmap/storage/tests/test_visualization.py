import shutil

import cloudvolume
import dask
import dask.array as da
import numpy as np
import pytest
import xarray as xr

from starmap import io, storage


@pytest.mark.skipif(not shutil.which("igneous"), reason="requires igneous install")
@pytest.mark.parametrize(
    "shape, layer_type, dtype, expected_dtype, expected_mips",
    [
        ((1, 3, 5, 16, 16), "segmentation", np.int16, np.uint16, (0,)),
        ((1, 3, 5, 16, 16), "segmentation", np.int32, np.uint32, (0,)),
        ((1, 3, 5, 16, 16), "segmentation", np.int64, np.uint64, (0,)),
        ((1, 3, 16, 128, 128), "image", np.uint16, np.uint16, (0,)),
        ((1, 3, 32, 256, 256), "image", np.uint16, np.uint16, (0, 1)),
    ],
)
def test_write_cloud_volume(
    tmp_path, shape, layer_type, dtype, expected_dtype, expected_mips
):
    path = str(tmp_path / "testvol")
    data = da.arange(np.prod(shape), dtype=dtype).reshape(shape)
    dims = ["round", "channel", "z", "y", "x"]
    coords = {dim: range(s) for dim, s in zip(dims, data.shape)}
    coords["encoding"] = (("round", "channel"), [[None, "re0c1", "combinatorial"]])
    coords["fluorophore"] = (("round", "channel"), [["fr0c0", "fr0c1", "fr0c2"]])
    attrs = {"resolution": [1, 1, 1]}
    data = xr.DataArray(data, dims=dims, coords=coords, attrs=attrs)
    tasks = storage.write_cloud_volume(data, str(path), layer_type)
    dask.compute(tasks)

    original = read_cloud_volume(path, subdir="viz")
    assert original.shape == shape[1:][::-1]
    assert original.dtype == expected_dtype

    downsampled = read_cloud_volume(path, subdir="cv")
    assert downsampled.shape == shape[1:][::-1]
    assert downsampled.dtype == expected_dtype
    for mip in expected_mips:
        assert downsampled.image.has_data(mip=mip)


def read_cloud_volume(path, subdir):
    cloudpath = "file://" + io.join(path, subdir)
    return cloudvolume.CloudVolume(cloudpath, progress=False)
