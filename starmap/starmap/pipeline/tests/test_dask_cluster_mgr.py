import atexit
from datetime import datetime
import pytest
import subprocess
import time

import dask_gateway

from starmap.pipeline.dask_cluster_mgr import ClusterError, ClusterManager, ClusterState


class DaskClusterMgrTestError(Exception):
    pass


@pytest.fixture(autouse=True)
def gateway_server(testdata):
    config_file = str(testdata / "dask_gateway_config.py")
    process = subprocess.Popen(
        ["dask-gateway-server", "-f", config_file],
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
            process.kill()

    atexit.register(cleanup)

    # TODO: Need to implement a timeout here in case the server does not come up.
    output_lines = []
    for stdout_line in iter(process.stdout.readline, ""):
        output_lines.append(stdout_line)
        if stdout_line.find(b"Dask-Gateway server started") >= 0:
            break
    else:
        output = "\n".join(output_lines)
        raise DaskClusterMgrTestError("Dask gateway did not start:\n%s" % output)
    yield
    process.kill()


@pytest.fixture
def mgr(models):
    now = datetime.now()
    clusters = [
        ("c1", 2, 2, 20, 0, None, 10, 80, now),
        ("c2", 8, 8, 180, 0, None, 3, 15, now),
    ]
    models.DaskCluster.insert(clusters)
    gateway = dask_gateway.Gateway("http://127.0.0.1:8000")
    return ClusterManager(gateway, models)


def test_local_cluster_backend(mgr):
    mgr.create_cluster("c1")

    state = mgr.get_desired_state("c1")
    assert state == ClusterState.RUN

    mgr.manage()
    cluster = mgr.get_cluster("c1")
    assert cluster is not None

    (mgr.query_state() & {"cluster_name": "c1"}).delete_quick()
    mgr.manage()
    with pytest.raises(ClusterError, match=r"Cluster not running: c1"):
        mgr.get_cluster("c1")
