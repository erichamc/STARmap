"""Common pytest fixtures for tests."""
import os
import pathlib

import pytest


@pytest.fixture
def testdata(request):
    testfile = pathlib.Path(request.node.fspath)
    return testfile.parent / "testdata"


@pytest.fixture
def testdata_big(testdata):
    path = testdata.with_suffix(".big")
    if not path.exists():
        pytest.skip("Large regression testdata not checked out")
    return path


# TODO: Find robust, pythonic way to determine if GPU present.
has_gpu = os.system("nvidia-smi >> /dev/null") == 0


def pytest_runtest_setup(item):
    needs_gpu = "gpu" in [mark.name for mark in item.iter_markers()]
    if needs_gpu and not has_gpu:
        pytest.skip("GPU not present: tests using GPU being skipped.")


@pytest.fixture
def random():
    """Sets a deterministic seed for the numpy random number generator."""
    import numpy as np

    np.random.seed(42)


@pytest.fixture
def darandom():
    """Sets a deterministic seed for the dask random number generator."""
    import dask.array as da

    da.random.seed(42)
