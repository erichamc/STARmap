"""Tests for normalization.py module."""
import pytest

import dask.array as da
from dask.array.utils import assert_eq
import numpy as np
from skimage import data as skdata
import xarray as xr

from starmap import normalization

# @pytest.mark.smoke
# @pytest.mark.parametrize('chunked', [False, True])
# @pytest.mark.parametrize('image, reference, expected', [
#     ([4, 4, 4, 4, 4, 30, 4, 4], [10, 10, 10, 10, 20, 10, 10, 10], [10, 10, 10, 10, 10, 20, 10, 10]),
#     ([2, 5, 5, 2, 2, 2, 2, 2], [42, 10, 10, 10, 10, 42, 42, 42], [26, 42, 42, 26, 26, 26, 26, 26]),
# ])
# def test_normalize_fixed(image, reference, expected, chunked):
#     if chunked:
#         image = da.from_array(image, chunks=4)
#         reference = da.from_array(reference, chunks=4)
#         expected = da.from_array(expected, chunks=8)

#     actual = normalization.normalize(image, reference)
#     assert_eq(actual, expected)

#     actual = normalization.normalize_stack(np.stack([image, reference]), 1)
#     assert_eq(actual, np.stack([expected, reference]))

#     actual = normalization.normalize_stack(np.stack([reference, image]), 0)
#     assert_eq(actual, np.stack([reference, expected]))

# @pytest.mark.smoke
# @pytest.mark.parametrize('image, reference', [
#     (np.arange(10, dtype=np.uint16), np.arange(100, dtype=np.uint16)),
#     (np.random.randint(0, 10, 4, dtype=np.uint16), np.ones(3, dtype=np.uint16)),
#     (np.array([1, 1, 2, 2, 3, 3], dtype=np.uint8), np.array([4, 4, 4, 5, 5, 5, 6, 6, 6], dtype=np.uint8)),
#     (skdata.chelsea()[..., 0], skdata.astronaut()[..., 0]),
# ])
# def test_normalize_empirical(image, reference):
#     actual = normalization.normalize(image, reference).compute()

#     actual_values, actual_quantiles = calculate_image_empirical_pdf(actual)
#     reference_values, reference_quantiles = calculate_image_empirical_pdf(reference)

#     for i, actual_value in enumerate(actual_values):
#         closest_id = (np.abs(reference_values - actual_value)).argmin()
#         np.testing.assert_almost_equal(actual_quantiles[i], reference_quantiles[closest_id], decimal=1)

# def calculate_image_empirical_pdf(image):
#     values, counts = np.unique(image, return_counts=True)
#     quantiles = np.cumsum(counts) / image.size
#     return values, quantiles


@pytest.mark.smoke
def test_normalize_arr():
    data = [
        np.arange(24).reshape((6, 2, 2)),
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(68, 20, -2).reshape((6, 2, 2)),
    ]
    data = np.stack(data)[None]

    coords = {'round': [2], 'channel': [3, 4, 1], 'z': range(6), 'y': [0, 1], 'x': [0, 1]}
    arr = xr.DataArray(data,
                       dims=['round', 'channel', 'z', 'y', 'x'],
                       coords=coords,
                       name='test_image',
                       attrs={'foo': 'bar'})
    arr_norm = normalization.normalize_arr(arr, 4)  # channel 4 is the channel index 1

    data_expected = [
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(33, 9, -1).reshape((6, 2, 2)),
    ]
    data_expected = np.stack(data_expected)[None]
    arr_expected = xr.DataArray(data_expected,
                                dims=['round', 'channel', 'z', 'y', 'x'],
                                coords=coords,
                                name='test_image',
                                attrs={'foo': 'bar'})

    xr.testing.assert_identical(arr_norm, arr_expected)
