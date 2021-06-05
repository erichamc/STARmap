import atexit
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


@pytest.fixture(autouse=True)
def setup_db(models):
    clusters = [
        ("c1", 2, 2, 20, 0, None, 0, 0, 0, 0),
        ("c2", 8, 8, 180, 0, None, 0, 0, 0, 0),
    ]
    models.DaskCluster.insert(clusters)


@pytest.mark.slow("Takes many seconds to start of server and create db")
def test_dask_cluster_mgr(gateway, models):
    with pipeline.DaskClusterManager("c1", models, gateway) as mgr:
        # Verify kind is set correctly
        assert mgr.kind == "c1"  #
        # Verify the db entry is correct
        model = models.DaskClusterDetails.fetch1()
        assert model["cluster_kind"] == "c1"

    # Check that the db is cleaned up.
    assert len(models.DaskClusterDetails()) == 0

    # Non-existent cluster kind raises exception.
    with pytest.raises(pipeline.DaskClusterError):
        pipeline.DaskClusterManager("c3", models, gateway)

    # Check that the db is cleaned up.
    assert len(models.DaskClusterDetails()) == 0

    with pipeline.DaskClusterManager("local", models, gateway) as mgr:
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
