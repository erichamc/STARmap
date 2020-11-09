import pytest

import dask
import dask.array as da
import numpy as np
import xarray as xr

from starmap import storage


@pytest.mark.smoke
@pytest.mark.parametrize('shape, expected_mips', [((2, 2, 16, 128, 128), (0, )), ((2, 2, 32, 256, 256), (0, 1))])
def test_write_cloud_volume(tmp_path, shape, expected_mips):
    path = str(tmp_path / 'testvol')
    data = da.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    dims = ['round', 'channel', 'z', 'y', 'x']
    coords = {dim: range(s) for dim, s in zip(dims, data.shape)}
    coords['display'] = (('round', 'channel'), [['r0c0', 'r0c1'], ['r1c0', 'r1c1']])
    attrs = {'resolution': [1, 1, 1]}
    data = xr.DataArray(data, dims=dims, coords=coords, attrs=attrs)
    tasks = storage.write_cloud_volume(data, str(path), 'image')
    dask.compute(tasks)

    # pylint: disable=no-member
    for rnd in range(2):
        original = storage.read_cloud_volume(path, rnd, subdir='viz')
        assert original.shape == shape[1:][::-1]
        downsampled = storage.read_cloud_volume(path, rnd, subdir='cv')
        assert downsampled.shape == shape[1:][::-1]
        for mip in expected_mips:
            assert downsampled.image.has_data(mip=mip)
