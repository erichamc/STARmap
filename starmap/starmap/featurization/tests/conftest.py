"""Shared featurization testing configuration."""
import numpy as np
import pytest


@pytest.fixture
def positions():
    """Fixture of dot locations."""
    return np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])


@pytest.fixture
def image(positions):
    """Fixture to create rounds of a dataset containing barcoded dots."""
    import dask.array as da
    from trackpy.artificial import draw_spots

    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[np.array([0, 1])], size=2)
    img01 = draw_spots(shape, positions[np.array([2, 3])], size=3)
    img10 = draw_spots(shape, positions[np.array([0, 2])], size=4)
    img11 = draw_spots(shape, positions[np.array([1, 3])], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    return da.asarray(image)


@pytest.fixture
def df_detect():
    import pandas as pd

    columns = [
        None,
        "z_chunk",
        "y_chunk",
        "x_chunk",
        "mass",
        "z",
        "y",
        "x",
        "round_detected",
        "channel_detected",
    ]

    data = [
        [0, 10, 24, 11, 3860.12, 10, 24, 11, 0, 0],
        [1, 20, 14, 28, 3860.12, 20, 14, 28, 0, 0],
        [2, 10, 26, 29, 9360.46, 10, 26, 29, 0, 1],
        [3, 39, 20, 29, 9360.46, 39, 20, 29, 0, 1],
        [4, 10, 26, 29, 14012.18, 10, 26, 29, 1, 0],
        [5, 20, 14, 28, 14012.18, 20, 14, 28, 1, 0],
        [6, 10, 24, 11, 16219.83, 10, 24, 11, 1, 1],
        [7, 39, 20, 29, 16219.83, 39, 20, 29, 1, 1],
    ]
    dtypes = {
        "z": np.float32,
        "y": np.float32,
        "x": np.float32,
        "z_chunk": np.float32,
        "y_chunk": np.float32,
        "x_chunk": np.float32,
        "mass": np.float32,
        "round_detected": np.int8,
        "channel_detected": np.int8,
    }

    return pd.DataFrame(data, columns=columns).astype(dtypes).set_index(None)


@pytest.fixture
def df_detect0(df_detect):
    return df_detect[df_detect["round_detected"] == 0]


@pytest.fixture
def signal_measure():
    return np.array(
        [
            [[3401, 0], [0, 6103]],
            [[3401, 0], [5715, 0]],
            [[0, 4961], [5715, 0]],
            [[0, 4961], [0, 6103]],
        ],
        dtype=np.float32,
    )
