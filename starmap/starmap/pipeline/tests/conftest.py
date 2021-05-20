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


@pytest.fixture()
def schema_models(tmp_path, monkeypatch):
    monkeypatch.setenv("STARMAP_PROCESSED_DATA_PATH", str(tmp_path / "processed"))
    monkeypatch.setenv("STARMAP_VIZ_DATA_PATH", str(tmp_path / "viz"))
    monkeypatch.setenv("STARMAP_DB_PREFIX", "dev_test" + uuid.uuid4().hex[:16])
    from starmap import pipeline

    schema, models = pipeline.get_schema_and_models()
    yield schema, models
    schema.drop(force=True)


@pytest.fixture
def models(schema_models):
    return schema_models[1]
