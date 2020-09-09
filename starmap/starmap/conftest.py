"""Common pytest fixtures for tests."""
import os
import pytest

import numpy as np


@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    np.random.seed(42)


class TestQueue:
    def __init__(self):
        self.queue = None
        if 'SQS_QUEUE' in os.environ:
            from starmap import aws_queue  # pylint: disable=import-outside-toplevel
            self.queue = aws_queue.create()
            self.queue.purge()

    def check_and_purge(self, num):
        if self.queue:
            assert self.queue.enqueued == num
            self.queue.purge()


@pytest.fixture
def testqueue():
    return TestQueue()
