"""Tests of pipeline.py module."""
import pytest

import datajoint as dj

dj.config['enable_python_native_blobs'] = True


@pytest.fixture(autouse=True)
def fixture_models():
    # pylint: disable=no-member
    models = dj.create_virtual_module('pipeline_test_models.py', 'dev_test_pipeline')
    dj.config['safemode'] = False
    models.AcquisitionDoneFile.delete()
    dj.config['safemode'] = True
    yield models
    dj.config['safemode'] = False
    models.AcquisitionDoneFile.delete()
    dj.config['safemode'] = True


def test_index(client):
    response = client.get('/pipeline/')
    assert response.status_code == 200


def test_pipeine(client):
    response = client.get('/pipeline/pipeline')
    assert response.status_code == 200
    assert b'Pipeline Diagram' in response.data


def test_acquisitions(client):
    """Verify the creation, viewing, and listing of acquisitions."""
    url_list = '/pipeline/acquisition_list'

    response = client.get(url_list)
    assert response.status_code == 200

    data = {
        'acquisition_name': 'test_acquisition_name',
        'acquisition_done_file': 'test_acquisition_done_file',
    }
    response = client.post(url_list, data=data)
    assert response.status_code == 200
    assert b'test_acquisition_name' in response.data
    assert b'test_acquisition_done_file' in response.data

    # View created collection
    response = client.get('/pipeline/acquisition/test_acquisition_name')
    assert response.status_code == 200
    assert b'test_acquisition_name' in response.data


def test_stitch_params(client):
    url = '/pipeline/params/stitch'
    response = client.get(url)
    assert response.status_code == 200


def test_register_params(client):
    url = '/pipeline/params/register'
    response = client.get(url)
    assert response.status_code == 200


def test_detect_volume_params(client):
    url = '/pipeline/params/detect_volume'
    response = client.get(url)
    assert response.status_code == 200


def test_nucleus_detect_params(client):
    url = '/pipeline/params/nucleus_detect'
    response = client.get(url)
    assert response.status_code == 200


def test_nucleus_segment_params(client):
    url = '/pipeline/params/nucleus_segment'
    response = client.get(url)
    assert response.status_code == 200


def test_cell_body_segment_params(client):
    url = '/pipeline/params/cell_body_segment'
    response = client.get(url)
    assert response.status_code == 200


def test_analyze_params(client):
    url = '/pipeline/params/analyze'
    response = client.get(url)
    assert response.status_code == 200
