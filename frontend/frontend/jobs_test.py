"""Tests of jobs frontend module."""


def test_jobs(client):
    """Verify the jobs page successfully loads."""
    response = client.get('/jobs')
    assert response.status_code == 200