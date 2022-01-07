import atexit
import hashlib
import socket
import subprocess
import time

import dask_gateway
import pytest

from starmap import pipeline


class DaskClusterMgrTestError(Exception):
    pass


@pytest.fixture
def gateway(testdata, find_free_port):
    port = find_free_port()
    config_file = str(testdata / "dask_gateway_config.py")
    process = subprocess.Popen(
        ["dask-gateway-server", "-f", config_file, "--Proxy.address", f":{port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    # Make sure the server is killed if a test fails or is interrupted.
    def cleanup():
        timeout_sec = 5
        p_sec = 0
        for _ in range(timeout_sec):
            if process.poll() is None:
                time.sleep(1)
                p_sec += 1
        if p_sec >= timeout_sec:
            process.terminate()

    atexit.register(cleanup)

    # TODO: Need to implement a timeout here in case the server does not come up.
    output_lines = []
    for stdout_line in iter(process.stdout.readline, ""):
        print(stdout_line)
        output_lines.append(stdout_line)
        # Serving actually doesn't seem to start until the 200 GET on the routes
        # endpoint is served.  This may break someday...
        # if stdout_line.find(b"Dask-Gateway server started") >= 0:
        if stdout_line.find(b"200 GET /api/v1/routes") >= 0:
            break
    else:
        output = "\n".join(output_lines)
        raise DaskClusterMgrTestError("Dask gateway did not start:\n%s" % output)

    return dask_gateway.Gateway(f"http://127.0.0.1:{port}")

    process.terminate()


@pytest.mark.slow("Takes many seconds to start of server and create db")
def test_dask_cluster_mgr(gateway, models):
    cluster_defn = {
        "worker_cores": 1,
        "reserved_cores": 15,
        "worker_memory": 90,
        "start_workers": 1,
        "num_workers": 1,
        "num_gpus": 1,
        "node_pool": "stitcher",
        "adapt": False,
    }
    with pipeline.DaskClusterManager(
        "c1", cluster_defn, None, models.DaskClusterDetails, gateway, "test_token"
    ) as mgr:
        # Verify kind is set correctly
        assert mgr.kind == "c1"  #
        # Verify the db entry is correct
        model = models.DaskClusterDetails.fetch1()
        assert model["cluster_kind"] == "c1"

    # Check that the db is cleaned up.
    assert len(models.DaskClusterDetails()) == 0

    cluster_defn = {
        "worker_cores": 0,
        "reserved_cores": 0,
        "worker_memory": 0,
        "start_workers": 0,
        "num_workers": 0,
        "num_gpus": 0,
        "node_pool": None,
        "adapt": False,
    }
    with pipeline.DaskClusterManager(
        "local", cluster_defn, None, models.DaskClusterDetails, gateway, "test_token"
    ) as mgr:
        assert mgr.kind == "local"
        assert mgr.client is None
        assert mgr.cluster is None
        # The following should be no-ops for local cluster.
        mgr.scale_or_adapt()
        mgr.scale()
        mgr.adapt()

    # Check that the db is cleaned up.
    assert len(models.DaskClusterDetails()) == 0

    # TODO: Test scaling non-local cluster by giving the gateway access to resources.


@pytest.mark.slow("Takes many seconds to start of server and create db")
def test_existing_cluster(gateway, models):
    cluster_defn = {
        "worker_cores": 1,
        "reserved_cores": 15,
        "worker_memory": 90,
        "start_workers": 1,
        "num_workers": 1,
        "num_gpus": 1,
        "node_pool": "stitcher",
        "adapt": False,
    }

    api_token = "test"
    api_token_hash = hashlib.md5(api_token.encode()).hexdigest()
    hostname = socket.gethostname()

    models.DaskClusterDetails.insert1(
        dict(
            api_token_hash=api_token_hash,
            hostname=hostname,
            cluster_kind="c1",
            cluster_name="existingcluster",
        )
    )

    with pipeline.DaskClusterManager(
        "c1",
        cluster_defn,
        None,
        models.DaskClusterDetails,
        gateway,
        api_token,
    ) as mgr:
        restrict = dict(api_token_hash=api_token_hash, hostname=hostname)
        cluster_name = (models.DaskClusterDetails & restrict).fetch1("cluster_name")
        assert cluster_name != "existingcluster"
        assert cluster_name == mgr.cluster.name
