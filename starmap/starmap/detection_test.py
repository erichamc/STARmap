"""Tests for detection.py."""

import dask.array as da
import numpy as np
import pytest
from skimage import draw
import xarray as xr

from starmap import detection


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


@pytest.mark.smoke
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


@pytest.mark.smoke
def test_detect_volume_slice():
    coords = {
        'round': range(2),
        'channel': range(3),
        'encoding': (('round', 'channel'), [['blue', 'DAPI', 'yellow'], ['DAPI', 'red', 'green']])
    }
    data = xr.DataArray(da.arange(2 * 3 * 16 * 32 * 32).reshape(2, 3, 16, 32, 32),
                        dims=['round', 'channel', 'z', 'y', 'x'],
                        coords=coords,
                        name='image',
                        attrs={'resolution': [1, 1, 1]})

    actual = detection.detect_volume_slice(data, 0, 'DAPI')
    expected_coords = {'encoding': (('round', 'channel'), [['DAPI']]), 'round': [0], 'channel': [1]}
    size = 16 * 32 * 32
    expected = xr.DataArray(da.arange(size, 2 * size).reshape(1, 1, 16, 32, 32),
                            dims=['round', 'channel', 'z', 'y', 'x'],
                            coords=expected_coords,
                            name='image',
                            attrs={'resolution': [1, 1, 1]})
    xr.testing.assert_identical(actual, expected)
    assert actual.dtype == expected.dtype
