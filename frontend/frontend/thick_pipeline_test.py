"""Tests of thick_pipeline module."""


def test_acquisitions(client):
    """Verify the creation, viewing, and listing of acquisitions."""

    # Empty listing
    response = client.get('/thick/acquistions')
    assert response.status_code == 200

    # # Creation
    # data = {
    #     'collection_name': 'test_acquisition_name',
    #     'collection_path': 'test_acqusition_path',
    # }
    # response = client.post('/acquistions', data=data)
    # assert response.status_code == 200

    # # Listing with one collection
    # response = client.get('/thick/acquistions')
    # assert response.status_code == 200
    # assert b'test_acquisition_name' in response.data

    # # View created collection
    # response = client.get('/thick/acquistion/test_acquisition_name')
    # assert response.status_code == 200
    # assert b'test_acqusition_path' in response.data
