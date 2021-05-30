"""Common pytest fixtures for tests."""
import os
import pathlib

import pytest

# TODO: Find robust, pythonic way to determine if GPU present.
has_gpu = os.system("nvidia-smi >> /dev/null") == 0


def pytest_runtest_setup(item):
    needs_gpu = "gpu" in [mark.name for mark in item.iter_markers()]
    if needs_gpu and not has_gpu:
        pytest.skip("GPU not present: tests using GPU being skipped.")


@pytest.fixture
def testdata_big():
    path = os.environ.get("TESTDATA_BIG")
    if path:
        return pathlib.Path(path)
    else:
        pytest.skip(
            "The TESTDATA_BIG env var is not set: tests using big data skipped."
        )


@pytest.fixture
def random():
    """Sets a deterministic seed for the numpy random number generator."""
    import numpy as np

    np.random.seed(42)


@pytest.fixture
def mxrandom():
    """Sets a deterministic seed for the mxnet random number generator."""
    import mxnet

    mxnet.random.seed(42)


@pytest.fixture
def darandom():
    """Sets a deterministic seed for the dask random number generator."""
    import dask.array as da

    da.random.seed(42)


@pytest.fixture
def testdata():
    return pathlib.Path(__file__).parent / "testdata"
