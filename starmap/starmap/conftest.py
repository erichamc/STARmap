"""Common pytest fixtures for tests."""

import numpy as np
import pytest


@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    np.random.seed(42)
