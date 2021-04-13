"""Common pytest fixtures for tests."""
import os
import pathlib

import pytest


@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    import numpy as np

    np.random.seed(42)


@pytest.fixture
def mxrandom():
    """Sets a deterministic seed for the mxnet random number generator."""
    import mxnet

    mxnet.random.seed(42)


@pytest.fixture
def darandom():
    """Sets a deterministic seed for the mxnet random number generator."""
    import dask.array as da

    da.random.seed(42)


class TestQueue:
    def __init__(self):
        self.queue = None
        if "SQS_QUEUE" in os.environ:
            from starmap import aws_queue

            self.queue = aws_queue.create()
            self.queue.purge()

    def check_and_purge(self, num):
        if self.queue:
            assert self.queue.enqueued == num
            self.queue.purge()


@pytest.fixture
def testqueue():
    return TestQueue()


@pytest.fixture
def testdata_big():
    dirname = os.environ["TESTDATA_BIG"]
    return pathlib.Path(dirname)


@pytest.fixture
def testdata():
    return pathlib.Path(__file__).parent / "testdata"
