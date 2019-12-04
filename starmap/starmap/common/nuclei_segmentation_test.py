"""End-to-end tests for nuclei_segmentation module."""
import numpy as np
import pytest

from . import nuclei_segmentation as ns

WATERSHED_TEST_PARAMS = 'metric, touching, max_method, shed_parallel, expected1, expected2'
WATERSHED_TESTS = [
    ('background_distance', False, 'region_max', False, 125, 125),
    ('data', False, 'region_max', False, 125, 125),
    ('background_distance', True, 'region_max', False, 342, 336),
    ('data', True, 'region_max', False, 333, 345),
] + [
    ('background_distance', False, 'local_max', False, 125, 125),
    ('data', False, 'local_max', False, 125, 125),
    ('background_distance', True, 'local_max', False, 342, 336),
    ('data', True, 'local_max', False, 333, 345),
] + [
    ('background_distance', False, 'region_max', True, 125, 125),
]


@pytest.mark.parametrize(WATERSHED_TEST_PARAMS, WATERSHED_TESTS)
def test_watershed(smoothed_image, voxel_size, metric, touching, max_method, shed_parallel, expected1, expected2):
    """Verify the basic watershed algorithm using background distance and skimage runs end-to-end."""

    mask = np.zeros(smoothed_image.shape, dtype=np.bool)
    if touching:
        mask[2:9, 2:9, 2:9] = True
        mask[7:14, 7:14, 7:14] = True
    else:
        mask[2:7, 2:7, 2:7] = True
        mask[9:14, 9:14, 9:14] = True

    params = {
        'nuclei_segmentation_method': 'watershed',
        'nuclei_segmentation_maxima_method': max_method,
        'nuclei_segmentation_watershed_parallel': shed_parallel,
        'nuclei_segmentation_metric': metric,
        'nuclei_segmentation_footprint_xy': 5,
        'nuclei_segmentation_footprint_z': 5,
        'nuclei_segmentation_connectivity': 4,
    }

    result = ns.run(smoothed_image, mask, voxel_size, params)
    assert np.max(result) == 2
    assert np.count_nonzero(result == 1) == expected1
    assert np.count_nonzero(result == 2) == expected2
