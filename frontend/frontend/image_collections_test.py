"""Tests of image_collections module."""
from pathlib import Path


def test_image_collections(client):
    """Verify the creation, viewing, and listing of image_collections."""

    # Empty listing
    response = client.get('/image_collections')
    assert response.status_code == 200

    # Creation
    location = Path(__file__).parent.joinpath('testdata', 'test_image_collection')
    data = {
        'collection_name': 'test_collection_name',
        'collection_location': location,
        'collection_description': 'Test Collection Description',
    }
    response = client.post('/image_collections', data=data)
    assert response.status_code == 200

    # Listing with one collection
    response = client.get('/image_collections')
    assert response.status_code == 200
    assert b'test_collection_name' in response.data

    # View created collection
    response = client.get('/image_collections/test_collection_name')
    assert response.status_code == 200
    assert b'Test Collection Descriptioan' in response.data
