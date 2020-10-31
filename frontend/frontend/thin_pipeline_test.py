"""Tests of thin_pipeline module."""
import pytest

import datajoint as dj

dj.config['enable_python_native_blobs'] = True


@pytest.fixture(autouse=True)
def fixture_models():
    # pylint: disable=no-member
    models = dj.create_virtual_module('thin_test_models.py', 'dev_test_thin')
    dj.config['safemode'] = False
    models.AcquisitionDoneFile.delete()
    dj.config['safemode'] = True
    yield models
    dj.config['safemode'] = False
    models.AcquisitionDoneFile.delete()
    dj.config['safemode'] = True


def test_index(client):
    response = client.get('/thin/')
    assert response.status_code == 200


def test_pipeine(client):
    response = client.get('/thin/pipeline')
    assert response.status_code == 200
    assert b'Pipeline Diagram' in response.data


def test_acquisitions(client):
    """Verify the creation, viewing, and listing of acquisitions."""
    url_list = '/thin/acquisition_list'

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
    response = client.get('/thin/acquisition/test_acquisition_name')
    assert response.status_code == 200
    assert b'test_acquisition_name' in response.data


def test_stitch_params(client):
    url = '/thin/params/stitch'
    response = client.get(url)
    assert response.status_code == 200


def test_preprocess_params(client):
    url = '/thin/params/preprocess'
    response = client.get(url)
    assert response.status_code == 200


def test_normalize_params(client):
    url = '/thin/params/normalize'
    response = client.get(url)
    assert response.status_code == 200


def test_register_params(client):
    url = '/thin/params/register'
    response = client.get(url)
    assert response.status_code == 200


def test_featurize_params(client):
    url = '/thin/params/featurize'
    response = client.get(url)
    assert response.status_code == 200
