"""Tests of pipeline.py module."""
import datajoint as dj
import stringcase

dj.config["enable_python_native_blobs"] = True


def test_endpoints(client, models):
    """Test basic usability of base endpoint.  No manipulation is done."""
    endpoints = [
        "",
        "acquisition_list",
        "specification_list",
        "processing_list",
        "params",
        "diagram",
        # "dask_clusters",
        "jobs_list",
    ]
    for endpoint in endpoints:
        response = client.get("/" + endpoint)
        assert response.status_code == 200, endpoint

    params_names = [a for a in models.__dict__.keys() if a.endswith("Params")]
    for params_name in params_names:
        endpoint = stringcase.snakecase(params_name[:-6])  # Remove params
        endpoint = "/params/" + endpoint
        response = client.get(endpoint)
        assert response.status_code == 200, endpoint


def test_acquisitions(client):
    """Verify the creation and viewing of an acquisitions."""
    data = {
        "acquisition_name": "test_acquisition_name",
        "acquisition_done_file": "test_acquisition_done_file",
    }
    response = client.post("/acquisition_list", data=data)
    assert response.status_code == 200
    assert b"test_acquisition_name" in response.data
    assert b"test_acquisition_done_file" in response.data

    response = client.get("/acquisition_get/test_acquisition_name")
    assert response.status_code == 200
    assert b"test_acquisition_name" in response.data
