"""Tests of main frontend module."""


def test_index(client):
    """Verify the server successfully starts."""
    response = client.get('/')
    assert response.status_code == 200
