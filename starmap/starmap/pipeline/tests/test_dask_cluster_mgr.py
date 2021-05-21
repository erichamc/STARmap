import atexit
import os
import subprocess
import time
from datetime import datetime

import dask_gateway
import pytest

from starmap.pipeline.dask_cluster_mgr import ClusterError, ClusterManager, ClusterState


class DaskClusterMgrTestError(Exception):
    pass


@pytest.fixture
def gateway_server(testdata, find_free_port):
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

    yield f"http://127.0.0.1:{port}"

    process.terminate()


@pytest.fixture
def mgr(models, gateway_server):
    now = datetime.now()
    clusters = [
        ("c1", 2, 2, 20, 0, None, 10, 80, now),
        ("c2", 8, 8, 180, 0, None, 3, 15, now),
    ]
    models.DaskCluster.insert(clusters)
    gateway = dask_gateway.Gateway(gateway_server)
    return ClusterManager(gateway, models)


@pytest.mark.skipif(
    os.getenv("FORCE_SKIPPED") is None,
    reason="Succeeds, but raises exceptions that are confusing.",
)
@pytest.mark.slow("Takes many seconds to start of server and create db")
def test_dask_cluster_mgr(mgr):
    mgr.set_desired_state("c1", ClusterState.RUN)
    mgr.manage()
    cluster = mgr.get_cluster("c1")
    assert cluster is not None
    with pytest.raises(ClusterError, match=r"Cluster not running: c2"):
        mgr.get_cluster("c2")

    cluster_id = cluster.name

    mgr.manage()
    cluster = mgr.get_cluster("c1")
    assert cluster is not None
    assert cluster.name == cluster_id  # ID should not have changed.
    with pytest.raises(ClusterError, match=r"Cluster not running: c2"):
        mgr.get_cluster("c2")

    mgr.set_desired_state("c1", ClusterState.RESTART)
    mgr.manage()
    cluster = mgr.get_cluster("c1")
    assert cluster is not None
    assert cluster.name != cluster_id  # ID has changed
    with pytest.raises(ClusterError, match=r"Cluster not running: c2"):
        mgr.get_cluster("c2")

    cluster_id = cluster.name

    mgr.set_desired_state("c1", ClusterState.PAUSE)
    mgr.manage()
    cluster = mgr.get_cluster("c1")
    assert cluster is not None
    assert cluster.name == cluster_id  # ID should not have changed.
    with pytest.raises(ClusterError, match=r"Cluster not running: c2"):
        mgr.get_cluster("c2")

    mgr.set_desired_state("c1", ClusterState.SHUTDOWN)
    mgr.manage()
    with pytest.raises(ClusterError, match=r"Cluster not running: c1"):
        mgr.get_cluster("c1")
    with pytest.raises(ClusterError, match=r"Cluster not running: c2"):
        mgr.get_cluster("c2")
