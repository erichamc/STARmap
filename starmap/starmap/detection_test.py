"""Tests for detection.py."""

import dask.array as da
import numpy as np
import pytest
from skimage import draw
import xarray as xr

from . import detection


def detection_arr(with_hole):
    """Basic 3-d image with a sphere, optionally containing a empty hold inside."""
    np.random.seed(42)
    img_size = (16, 16, 16)
    noise_sigma = 4

    img = np.zeros(img_size)
    img[3:12, 3:12, 3:12] = 50 * draw.ellipsoid(3, 3, 3)
    if with_hole:
        img[7:9, 7:9, 7:9] = 0
    img += np.random.normal(0, noise_sigma, size=img_size)

    arr = da.from_array(img, chunks=8)
    return xr.DataArray(arr, coords=[(dim, range(dim_size)) for dim, dim_size in zip(['z', 'y', 'x'], img_size)])


DETECT_TESTDATA = [
    (False, 0, 155),
    (True, 0, 148),
    (False, 8, 155),
    (True, 8, 155),
]


@pytest.mark.parametrize('with_hole, fill_volume, expected_nonzero', DETECT_TESTDATA)
def test_detect(with_hole, fill_volume, expected_nonzero):
    """Verify the basic sigma-clipping algorithm w/hysteresis runs end-to-end."""
    arr = detection_arr(with_hole)
    result = detection.detect(arr,
                              filter_size=1,
                              gaussian_sigma=None,
                              clip_sigma=(2, 2),
                              hysteresis_sigma=(2, 4),
                              fill_volume=fill_volume,
                              depth=8)
    assert np.count_nonzero(result) == expected_nonzero


def test_detect_volume_slice():
    data0 = xr.DataArray(da.arange(3 * 16 * 32 * 32).reshape(1, 3, 16, 32, 32),
                         dims=['round', 'channel', 'z', 'y', 'x'],
                         coords={'encoding': ('channel', ['DAPI', 'blue', 'yellow'])})
    data0 = data0.stack(volume=('round', 'channel'))

    data1 = xr.DataArray(da.arange(1 * 16 * 32 * 32).reshape(1, 1, 16, 32, 32),
                         dims=['round', 'channel', 'z', 'y', 'x'],
                         coords={
                             'round': [1],
                             'encoding': ('channel', ['DAPI'])
                         })
    data1 = data1.stack(volume=('round', 'channel'))

    data = xr.concat([data0, data1], dim='volume')
    data.name = 'image'
    data.attrs = {'resolution': [1, 1, 1]}

    actual = detection.detect_volume_slice(data, 0, 'DAPI')
    expected = xr.DataArray(da.arange(16 * 32 * 32).reshape(16, 32, 32),
                            dims=['z', 'y', 'x'],
                            coords={
                                'encoding': 'DAPI',
                                'round': 0,
                                'channel': 0
                            },
                            name='image',
                            attrs={'resolution': [1, 1, 1]})
    xr.testing.assert_identical(actual, expected)
    assert actual.dtype == expected.dtype
