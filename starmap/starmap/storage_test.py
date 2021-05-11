import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from starmap import storage


@pytest.mark.smoke
def test_pd_conversion():
    """Verify serialization/deserialization of dataframes."""
    arr = np.array([1, 2, 3], dtype=np.float32)
    frame = pd.DataFrame({"a": [1], "b": [arr]})
    value = storage.pd_to_bytes(frame)
    frame_read = storage.bytes_to_pd(value)
    pd.testing.assert_frame_equal(frame, frame_read)


@pytest.mark.smoke
def test_xr_conversion():
    """Verify serialization/deserialization of dataframes."""
    arr = xr.DataArray(
        np.arange(16).reshape((2, 8)).astype(np.float32),
        dims=["y", "x"],
        coords={"w": ("y", [42, 43])},
    )
    value = storage.xr_to_bytes(arr)
    arr_read = storage.bytes_to_xr(value)
    xr.testing.assert_identical(arr, arr_read)


@pytest.mark.smoke
@pytest.mark.parametrize(
    "shape, expected_mips",
    [((1, 2, 16, 128, 128), (0,)), ((1, 2, 32, 256, 256), (0, 1))],
)
def test_write_cloud_volume(tmp_path, shape, expected_mips):
    path = str(tmp_path / "testvol")
    data = da.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    dims = ["round", "channel", "z", "y", "x"]
    coords = {dim: range(s) for dim, s in zip(dims, data.shape)}
    coords["display"] = (("round", "channel"), [["r0c0", "r0c1"]])
    attrs = {"resolution": [1, 1, 1]}
    data = xr.DataArray(data, dims=dims, coords=coords, attrs=attrs)
    tasks = storage.write_cloud_volume(data, str(path), "image")
    dask.compute(tasks)

    # pylint: disable=no-member
    original = storage.read_cloud_volume(path, subdir="viz")
    assert original.shape == shape[1:][::-1]
    downsampled = storage.read_cloud_volume(path, subdir="cv")
    assert downsampled.shape == shape[1:][::-1]
    for mip in expected_mips:
        assert downsampled.image.has_data(mip=mip)
