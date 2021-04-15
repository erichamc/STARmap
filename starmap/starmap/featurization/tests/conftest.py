"""Shared featurization testing configuration."""
import dask.array as da
import numpy as np
import pandas as pd
from trackpy.artificial import draw_spots
import pytest


def df_create(data):
    columns = [
        None,
        "z",
        "y",
        "x",
        "mass",
        "round_detected",
        "channel_detected",
        "z_chunk",
        "y_chunk",
        "x_chunk",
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
def data_combinatorial(request):
    """Fixture with combinatorial testdata."""
    positions = np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])
    shape = (50, 50, 50)
    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[np.array([0, 1])], size=2)
    img01 = draw_spots(shape, positions[np.array([2, 3])], size=3)
    img10 = draw_spots(shape, positions[np.array([0, 2])], size=4)
    img11 = draw_spots(shape, positions[np.array([1, 3])], size=5)
    image = da.asarray(np.stack([[img00, img01], [img10, img11]]))
    df = df_create(
        [
            [0, 10, 24, 11, 3860.12, 0, 0, 10, 24, 11],
            [1, 20, 14, 28, 3860.12, 0, 0, 20, 14, 28],
            [4294967296, 10, 26, 29, 9360.46, 0, 1, 10, 26, 29],
            [4294967297, 39, 20, 29, 9360.46, 0, 1, 39, 20, 29],
        ]
    )

    signal = np.array(
        [
            [[3401, 0], [0, 6103]],
            [[3401, 0], [5715, 0]],
            [[0, 4961], [5715, 0]],
            [[0, 4961], [0, 6103]],
        ],
        dtype=np.float32,
    )

    return image, df, signal


@pytest.fixture
def data_combinatorial_chunked(data_combinatorial):
    image, df, signal = data_combinatorial

    image = image.rechunk({2: 25, 3: 25, 4: 25})

    df.index = [0, 4294967296, 47244640256, 55834574848]
    df.loc[df["z_chunk"] > 25, "z_chunk"] -= 25
    df.loc[df["y_chunk"] > 25, "y_chunk"] -= 25
    df.loc[df["x_chunk"] > 25, "x_chunk"] -= 25

    return image, df, signal


@pytest.fixture
def data_sequential():
    """Fixture with sequential testdata."""
    positions = np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])

    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[[3]], size=2)
    img01 = draw_spots(shape, positions[[2]], size=3)
    img10 = draw_spots(shape, positions[[0]], size=4)
    img11 = draw_spots(shape, positions[[1]], size=5)
    image = da.asarray(np.stack([[img00, img01], [img10, img11]]))

    df = df_create(
        [
            [0, 39, 20, 29, 3860.12, 0, 0, 39, 20, 29],
            [4294967296, 10, 26, 29, 9360.47, 0, 1, 10, 26, 29],
            [8589934592, 20, 14, 28, 14012.18, 1, 0, 20, 14, 28],
            [12884901888, 10, 24, 11, 16219.83, 1, 1, 10, 24, 11],
        ]
    )

    signal = np.array(
        [
            [[3401, 0], [0, 6103]],
            [[3401, 0], [5715, 0]],
            [[0, 4961], [5715, 0]],
            [[0, 4961], [0, 6103]],
        ],
        dtype=np.float32,
    )

    return image, df, signal


@pytest.fixture
def data_sequential_chunked(data_sequential):
    image, df, signal = data_sequential

    image = image.rechunk({2: 25, 3: 25, 4: 25})

    df.index = [21474836480, 47244640256, 73014444032, 103079215104]
    df.loc[df["z_chunk"] > 25, "z_chunk"] -= 25
    df.loc[df["y_chunk"] > 25, "y_chunk"] -= 25
    df.loc[df["x_chunk"] > 25, "x_chunk"] -= 25

    return image, df, signal
