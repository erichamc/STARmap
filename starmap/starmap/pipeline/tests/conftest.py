import os
import pathlib
import uuid

import pytest


# From: https://gist.github.com/bertjwregeer/0be94ced48383a42e70c3d9fff1f4ad0
@pytest.fixture(scope="session")
def find_free_port():
    """
    Returns a factory that finds the next free port that is available on the OS
    This is a bit of a hack, it does this by creating a new socket, and calling
    bind with the 0 port. The operating system will assign a brand new port,
    which we can find out using getsockname(). Once we have the new port
    information we close the socket thereby returning it to the free pool.
    This means it is technically possible for this function to return the same
    port twice (for example if run in very quick succession), however operating
    systems return a random port number in the default range (1024 - 65535),
    and it is highly unlikely for two processes to get the same port number.
    In other words, it is possible to flake, but incredibly unlikely.
    """

    def _find_free_port():
        import socket

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", 0))
        portnum = s.getsockname()[1]
        s.close()

        return portnum

    return _find_free_port


@pytest.fixture
def testdata():
    return pathlib.Path(__file__).parent / "testdata"


@pytest.fixture(autouse=True)
def output_paths(tmp_path, monkeypatch):
    """Required env vars for the pipeline to run."""
    monkeypatch.setenv("PROCESSING_PATH", str(tmp_path / "processing"))
    monkeypatch.setenv("VISUALIZATION_PATH", str(tmp_path / "visualization"))


@pytest.fixture
def dj_env(monkeypatch):
    required_env_vars = ["DJ_HOST", "DJ_USER", "DJ_PASS"]
    missing_env_vars = [var for var in required_env_vars if not os.environ.get(var)]
    if missing_env_vars:
        pytest.skip(
            "The %s env var is not set: tests using datajoint db are skipped."
            % ", ".join(missing_env_vars)
        )
        return

    monkeypatch.setenv("STARMAP_DB", "dev_test" + uuid.uuid4().hex[:16])


@pytest.fixture()
def schema_models(dj_env):
    from starmap import pipeline

    schema, models = pipeline.get_schema_and_models()
    yield schema, models
    schema.drop(force=True)


@pytest.fixture
def models(schema_models):
    return schema_models[1]


@pytest.fixture
def cluster_mgr(schema_models):
    from starmap import pipeline

    schema, models = schema_models
    cluster_defn = {
        "worker_cores": 0,
        "reserved_cores": 0,
        "worker_memory": 0,
        "min_workers": 0,
        "num_workers": 0,
        "num_gpus": 0,
        "node_pool": None,
        "adapt": False,
    }

    computed_tables = pipeline.get_sorted_computed_tables(schema, models)
    # Local clusters use max_calls=0 (which will be None) for all tables.
    table_join = {t: (None, 0) for t in computed_tables}
    return pipeline.DaskClusterManager(
        "local", cluster_defn, table_join, models.DaskClusterDetails, api_token="test"
    )
