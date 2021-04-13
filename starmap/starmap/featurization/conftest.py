"""Shared featurization testing configuration."""
import pytest

import dask.array as da
import numpy as np
from trackpy.artificial import draw_spots


@pytest.fixture(name='positions')
def positions_fixture():
    """Fixture of dot locations."""
    return np.array([[5, 14, 28], [8, 24, 11], [8, 26, 29], [44, 41, 29]])


@pytest.fixture(name='image')
def image_fixture(positions):
    """Fixture to create rounds of a dataset containing barcoded dots."""
    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[np.array([0, 1])], size=2)
    img01 = draw_spots(shape, positions[np.array([2, 3])], size=3)
    img10 = draw_spots(shape, positions[np.array([0, 2])], size=4)
    img11 = draw_spots(shape, positions[np.array([1, 3])], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    return da.asarray(image)
