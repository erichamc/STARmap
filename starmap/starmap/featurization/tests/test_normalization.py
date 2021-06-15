"""Tests for normalization.py module."""
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap import featurization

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
def test_normalize():
    # 3-channels of data
    arr = [
        np.arange(24).reshape((6, 2, 2)),
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(68, 20, -2).reshape((6, 2, 2)),
    ]
    arr = np.stack(arr)

    arr_norm = featurization.normalize(arr, 1)

    arr_expected = [
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(10, 34).reshape((6, 2, 2)),
        np.arange(33, 9, -1).reshape((6, 2, 2)),
    ]
    arr_expected = np.stack(arr_expected)

    assert_eq(arr_norm, arr_expected)
