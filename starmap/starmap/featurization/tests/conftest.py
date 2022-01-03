"""Shared featurization test data and configuration."""
import collections

import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
from trackpy.artificial import draw_spots

CombinatorialTestData = collections.namedtuple(
    "CombinatorialTestData",
    ["image", "barcode_to_gene", "df_coords", "df_signal", "df_gene", "df_barcode"],
)
SequentialTestData = collections.namedtuple(
    "CombinatorialTestData",
    ["image", "df_coords", "df_signal"],
)


def df_create(data):
    dtypes = {
        "feature": np.int64,
        "z": np.float32,
        "y": np.float32,
        "x": np.float32,
        "mass": np.float32,
        "channel_detected": np.int8,
        "round_detected": np.int8,
    }
    return pd.DataFrame(data, columns=dtypes.keys()).astype(dtypes).set_index("feature")


@pytest.fixture
def comb_testdata():
    """Fixture with combinatorial testdata."""
    positions = np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])
    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[np.array([0, 1])], size=2)
    img01 = draw_spots(shape, positions[np.array([2, 3])], size=3)
    img10 = draw_spots(shape, positions[np.array([0, 2])], size=4)
    img11 = draw_spots(shape, positions[np.array([1, 3])], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    image = da.asarray(image)

    # Even indices are channel0 chunk, odd indices are channel1 chunk
    df_coords = df_create(
        [
            [0, 10, 24, 11, 3860.12, 0, 0],  # positions[1]
            [1, 10, 26, 29, 9360.46, 1, 0],  # positions[2]
            [2, 20, 14, 28, 3860.12, 0, 0],  # positions[0]
            [3, 39, 20, 29, 9360.46, 1, 0],  # positions[3]
        ]
    )
    signal = np.array(
        [
            [[3401, 0], [0, 6103]],  # 01
            [[0, 4961], [5715, 0]],  # 10
            [[3401, 0], [5715, 0]],  # 00
            [[0, 4961], [0, 6103]],  # 11
        ],
        dtype=np.float32,
    )
    round_detected = [0, 0, 0, 0]
    channel_detected = [0, 1, 0, 1]
    df_signal = array_to_dataframe(signal, round_detected, channel_detected)

    barcode_to_gene = {
        (0, 0): "geneA",
        (0, 1): "geneB",
        (1, 0): "geneC",
        (1, 1): "geneD",
    }

    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())
    df_gene = pd.DataFrame(
        {
            "gene": pd.Series(["geneB", "geneC", "geneA", "geneD"], dtype=gene_dtype),
            "num_bad_calls": np.int8(0),
        },
        index=pd.Series(range(4), name="feature"),
    )

    df_barcode = pd.DataFrame(
        {
            "round": np.array([0, 1, 0, 1, 0, 1, 0, 1], np.int8),
            "call": np.array([0, 1, 1, 0, 0, 0, 1, 1], np.int8),
            "confidence": np.full(8, np.inf, np.float32),
        },
        index=pd.Series([0, 0, 1, 1, 2, 2, 3, 3], name="feature"),
    )

    return CombinatorialTestData(
        image, barcode_to_gene, df_coords, df_signal, df_gene, df_barcode
    )


@pytest.fixture
def comb_testdata_chunked(comb_testdata):
    chunked_index = [0, 3, 1, 5]

    df_coords = comb_testdata.df_coords
    df_coords.index = pd.Series(chunked_index, name="feature")
    df_coords = df2array(df_coords)

    df_signal = comb_testdata.df_signal
    df_signal.index = df_signal.index.map(pd.Series(chunked_index))

    return CombinatorialTestData(
        comb_testdata.image.rechunk({2: 25, 3: 25, 4: 25}),
        comb_testdata.barcode_to_gene,
        df_coords,
        df_signal,
        comb_testdata.df_gene,
        comb_testdata.df_barcode,
    )


@pytest.fixture
def seq_testdata():
    """Fixture with sequential testdata."""
    positions = np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])
    shape = (50, 50, 50)

    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[[0]], size=2)
    img01 = draw_spots(shape, positions[[1]], size=3)
    img10 = draw_spots(shape, positions[[2]], size=4)
    img11 = draw_spots(shape, positions[[3]], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    image = da.asarray(image)

    df_coords = df_create(
        [
            [0, 10, 24, 11, 9360.47, 1, 0],  # positions[1]
            [1, 10, 26, 29, 14012.18, 0, 1],  # positions[2]
            [2, 20, 14, 28, 3860.12, 0, 0],  # positions[0]
            [3, 39, 20, 29, 16219.83, 1, 1],  # positions[3]
        ]
    )
    signal = np.array(
        [
            [[0, 4961], [0, 0]],
            [[0, 0], [5715, 0]],
            [[3401, 0], [0, 0]],
            [[0, 0], [0, 6103]],
        ],
        dtype=np.float32,
    )
    round_detected = [0, 1, 0, 1]
    channel_detected = [1, 0, 0, 1]
    df_signal = array_to_dataframe(signal, round_detected, channel_detected)
    return SequentialTestData(image, df_coords, df_signal)


@pytest.fixture
def seq_testdata_chunked(seq_testdata):
    chunked_index = [0, 11, 1, 13]

    df_coords = seq_testdata.df_coords
    df_coords.index = pd.Series(chunked_index, name="feature")
    ddf_array = df2array(df_coords)

    df_signal = seq_testdata.df_signal
    df_signal.index = df_signal.index.map(pd.Series(chunked_index))

    return SequentialTestData(
        seq_testdata.image.rechunk({2: 25, 3: 25, 4: 25}),
        ddf_array,
        df_signal,
    )


def array_to_dataframe(signal, round_detected, channel_detected):
    index_iters = tuple(range(s) for s in signal.shape)
    index = pd.MultiIndex.from_product(
        index_iters, names=["feature", "round", "channel"]
    )
    df = pd.Series(signal.reshape(-1), index=index, name="signal")
    df = df.reset_index(level=["round", "channel"])

    n_measures = np.prod(signal.shape[1:])  # round * channel
    round_detected = np.repeat(round_detected, n_measures)
    channel_detected = np.repeat(channel_detected, n_measures)
    df.insert(2, "in_round_detected", df["round"] == round_detected)
    df.insert(3, "in_channel_detected", df["channel"] == channel_detected)

    dtypes = {"round": np.int8, "channel": np.int8, "in_channel_detected": np.bool_}
    return df.astype(dtypes)


def df2array(df):
    ddf_array = np.empty((2, 2, 2), dtype=object)
    for z in range(2):
        dfz = cut(df, "z", z)
        for y in range(2):
            dfy = cut(dfz, "y", y)
            for x in range(2):
                dfx = cut(dfy, "x", x)
                ddf_array[z, y, x] = dd.from_pandas(dfx, npartitions=1, sort=False)
    return ddf_array


def cut(df, dim, idx):
    return df[(df[dim] > (25 * idx)) & (df[dim] < (25 * (idx + 1)))]
