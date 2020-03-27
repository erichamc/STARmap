"""Common pytest fixtures for tests."""

import numpy as np
import pytest


@pytest.fixture
def random():
    """Fixture to deterministically seed the random number generator."""
    np.random.seed(42)
