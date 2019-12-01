"""Tests of jobs frontend module."""


def test_stitching(client):
    """Verify listing and setting of stitching parameters."""
    response = client.get('/processing/stitching_params')
    assert response.status_code == 200

    data = {
        'stitching_method': 'crop',
        'stitching_max_displacement_x': 10,
        'stitching_max_displacement_y': 10,
        'stitching_max_displacement_z': 10,
    }
    response = client.post('/processing/stitching_params', data=data)
    assert response.status_code == 200

    response = client.get('/processing/stitching_params')
    assert response.status_code == 200
    assert b'crop' in response.data


def test_nuclei_detection(client):
    """Verify listing and setting of nuclei detection parameters."""
    response = client.get('/processing/nuclei_detection_params')
    assert response.status_code == 200

    data = {
        'nuclei_detection_median_filter_size_nm': 5000,
        'nuclei_detection_gaussian_filter_sigma_nm': 5000,
        'nuclei_detection_threshold_method': 'sigma_clipped_hysteresis',
        'nuclei_detection_clip_sigma': 4,
        'nuclei_detection_hysteresis_lo_sigma': 1,
        'nuclei_detection_hysteresis_hi_sigma': 3,
        'nuclei_detection_fill_radius_nm': 5000,
    }
    response = client.post('/processing/nuclei_detection_params', data=data)
    assert response.status_code == 200


def test_nuclei_segmentation(client):
    """Verify listing and setting of nuclei segmentation parameters."""
    response = client.get('/processing/nuclei_segmentation_params')
    assert response.status_code == 200

    data = {
        'nuclei_segmentation_method': 'watershed',
        'nuclei_segmentation_maxima_method': 'region_max',
        'nuclei_segmentation_metric': 'background_distance',
        'nuclei_segmentation_footprint_nm': 5000,
        'nuclei_segmentation_connectivity_nm': 5000,
        'nuclei_segmentation_watershed_parallel': 1,
    }
    response = client.post('/processing/nuclei_segmentation_params', data=data)
    assert response.status_code == 200