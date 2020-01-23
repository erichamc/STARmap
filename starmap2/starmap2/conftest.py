"""Common pytest fixtures for tests."""

import numpy as np
import pytest


@pytest.fixture
def random():
    np.random.seed(42)
