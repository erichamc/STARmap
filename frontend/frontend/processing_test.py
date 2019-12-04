"""Tests of processing frontend module."""
import pathlib


def test_processing_params(client):
    """Verify empty listing of processing."""
    response = client.get('/processing')
    assert response.status_code == 200


def test_stitching_params(client):
    """Verify empty listing of stitching parameters."""
    response = client.get('/processing/stitching_params')
    assert response.status_code == 200


def test_registration_params(client):
    """Verify empty listing of registration parameters."""
    response = client.get('/processing/registration_params')
    assert response.status_code == 200


def test_nuclei_detection_params(client):
    """Verify empty listing of nuclei detection parameters."""
    response = client.get('/processing/nuclei_detection_params')
    assert response.status_code == 200


def test_nuclei_segmentation_params(client):
    """Verify empty listing of nuclei segmentation parameters."""
    response = client.get('/processing/nuclei_segmentation_params')
    assert response.status_code == 200


def test_nuclei_segmentation_analysis_params(client):
    """Verify empty listing of nuclei segmentation analysis parameters."""
    response = client.get('/processing/nuclei_segmentation_analysis_params')
    assert response.status_code == 200


def test_cell_body_segmentation_params(client):
    """Verify empty listing of cell body segmentation parameters."""
    response = client.get('/processing/cell_body_segmentation_params')
    assert response.status_code == 200


def test_cell_body_segmentation_analysis_params(client):
    """Verify empty listing of cell body segmentation analysis parameters."""
    response = client.get('/processing/cell_body_segmentation_analysis_params')
    assert response.status_code == 200


def test_cell_body_segmentation_analysis_viz_params(client):
    """Verify empty listing of cell body segmentation analysis visualization parameters."""
    response = client.get('/processing/cell_body_segmentation_analysis_viz_params')
    assert response.status_code == 200


def test_processing_full(client):
    # Stitching
    data = {
        'stitching_method': 'crop',
        'stitching_displacement_x': 10,
        'stitching_displacement_y': 10,
        'stitching_displacement_z': 10,
    }
    response = client.post('/processing/stitching_params', data=data)
    assert response.status_code == 200
    assert b'<td>crop</td>' in response.data

    # Registration
    data = {
        'registration_method': 'fft_translation',
        'registration_base_round': 0,
        'registration_upsample_factor': 10,
    }
    response = client.post('/processing/registration_params', data=data)
    assert response.status_code == 200
    assert b'<td>fft_translation</td>' in response.data

    # Nuclei Detection
    data = {
        'nuclei_detection_median_filter_size_xy': 4,
        'nuclei_detection_median_filter_size_z': 2,
        'nuclei_detection_gaussian_filter_sigma_xy': 4,
        'nuclei_detection_gaussian_filter_sigma_z': 2,
        'nuclei_detection_threshold_method': 'sigma_clipped_hysteresis',
        'nuclei_detection_clip_sigma': 4,
        'nuclei_detection_hysteresis_lo_sigma': 1,
        'nuclei_detection_hysteresis_hi_sigma': 3,
        'nuclei_detection_fill_volume': 32,
    }
    response = client.post('/processing/nuclei_detection_params', data=data)
    assert response.status_code == 200
    assert b'<td>sigma_clipped_hysteresis</td>' in response.data

    # Nuclei Segmentation
    data = {
        'nuclei_segmentation_method': 'watershed',
        'nuclei_segmentation_maxima_method': 'region_max',
        'nuclei_segmentation_metric': 'background_distance',
        'nuclei_segmentation_footprint_xy': 4,
        'nuclei_segmentation_footprint_z': 2,
        'nuclei_segmentation_connectivity': 2,
        'nuclei_segmentation_watershed_parallel': 1,
    }
    response = client.post('/processing/nuclei_segmentation_params', data=data)
    assert response.status_code == 200
    assert b'<td>watershed</td>' in response.data

    # Nuclei Segmentation Analysis
    data = {
        'nuclei_segmentation_analysis_min_pixel_count': 8,
    }
    response = client.post('/processing/nuclei_segmentation_analysis_params', data=data)
    assert response.status_code == 200
    assert b'<td>8</td>' in response.data

    # Cell Body Segmentation
    data = {
        'cell_body_segmentation_method': 'constant_dilation',
        'cell_body_segmentation_dilation_size_xy': 1,
        'cell_body_segmentation_dilation_size_z': 2,
        'cell_body_segmentation_dilation_iterations': 2,
    }
    response = client.post('/processing/cell_body_segmentation_params', data=data)
    assert response.status_code == 200
    assert b'<td>constant_dilation</td>' in response.data

    # Cell Body Segmentation Analysis
    data = {
        'cell_body_segmentation_analysis_method': 'standard',
    }
    response = client.post('/processing/cell_body_segmentation_analysis_params', data=data)
    assert response.status_code == 200
    assert b'<td>standard</td>' in response.data

    # Cell Body Segmentation Analysis Viz
    data = {
        'cell_body_segmentation_analysis_viz_method': 'cell_body_pixel_count',
    }
    response = client.post('/processing/cell_body_segmentation_analysis_viz_params', data=data)
    assert response.status_code == 200
    assert b'<td>cell_body_pixel_count</td>' in response.data

    # Processing Params
    data = {
        'processing_params_name': 'test_processing_params',
        'stitching_params_id': 1,
        'registration_params_id': 1,
        'nuclei_detection_params_id': 1,
        'nuclei_segmentation_params_id': 1,
        'nuclei_segmentation_analysis_params_id': 1,
        'cell_body_segmentation_params_id': 1,
        'cell_body_segmentation_analysis_params_id': 1,
        'cell_body_segmentation_analysis_viz_params_id': 1,
    }
    response = client.post('/processing/processing_params', data=data)
    assert response.status_code == 200

    # Need to insert an image collection to test processing.
    location = pathlib.Path(__file__).parent.joinpath('testdata', 'test_image_collection')
    data = {
        'collection_name': 'test_collection_name',
        'collection_location': location,
        'collection_description': 'Test Collection Description',
    }
    response = client.post('/image_collections', data=data)
    assert response.status_code == 200

    # Processing
    data = {
        'collection_name': 'test_collection_name',
        'processing_params_name': 'test_processing_params',
    }
    response = client.post('/processing', data=data)
    assert response.status_code == 200
