"""Shared featurization test data and configuration."""
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from trackpy.artificial import draw_spots


def df_create(data):
    columns = [
        "feature",
        "z",
        "y",
        "x",
        "mass",
        "round_detected",
        "channel_detected",
    ]

    dtypes = {
        "feature": np.int64,
        "z": np.float32,
        "y": np.float32,
        "x": np.float32,
        "mass": np.float32,
        "round_detected": np.int8,
        "channel_detected": np.int8,
    }

    return pd.DataFrame(data, columns=columns).astype(dtypes).set_index("feature")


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
    image = np.stack([[img00, img01], [img10, img11]])
    # Even indices are channel0 chunk, odd indices are channel1 chunk
    df = df_create(
        [
            [0, 10, 24, 11, 3860.12, 0, 0],  # positions[1]
            [1, 10, 26, 29, 9360.46, 0, 1],  # positions[2]
            [2, 20, 14, 28, 3860.12, 0, 0],  # positions[0]
            [3, 39, 20, 29, 9360.46, 0, 1],  # positions[3]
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
    df_signal = array_to_dataframe(signal)

    barcode_to_gene = {"00": "geneA", "02": "geneB", "20": "geneC", "22": "geneD"}
    barcode = np.array([[0, 1], [1, 0], [0, 0], [1, 1]], dtype=np.int8)
    df["gene"] = ["geneB", "geneC", "geneA", "geneD"]
    df["num_bad_calls"] = [0, 0, 0, 0]
    gene_dtype = pd.CategoricalDtype(barcode_to_gene.values())
    df = df.astype({"gene": gene_dtype})
    return da.asarray(image), df, df_signal, barcode, barcode_to_gene


@pytest.fixture
def data_combinatorial_chunked(data_combinatorial):
    image, df, df_signal, barcode, barcode_to_gene = data_combinatorial
    image = image.rechunk({2: 25, 3: 25, 4: 25})
    df.index = [0, 11, 1, 13]  # In chunk-order
    df.index.name = "feature"
    ddf_array = df2array(df)
    df_signal.index = df_signal.index.map(pd.Series([0, 11, 1, 13]))
    return image, ddf_array, df_signal, barcode, barcode_to_gene


@pytest.fixture
def data_sequential():
    """Fixture with sequential testdata."""
    positions = np.array([[20, 14, 28], [10, 24, 11], [10, 26, 29], [39, 20, 29]])
    shape = (50, 50, 50)
    # Name pattern imgRC, where R=round and C=channel
    img00 = draw_spots(shape, positions[[0]], size=2)
    img01 = draw_spots(shape, positions[[1]], size=3)
    img10 = draw_spots(shape, positions[[2]], size=4)
    img11 = draw_spots(shape, positions[[3]], size=5)
    image = np.stack([[img00, img01], [img10, img11]])
    df_coords = df_create(
        [
            [0, 20, 14, 28, 3860.12, 0, 0],
            [1, 10, 24, 11, 9360.47, 0, 1],
            [2, 10, 26, 29, 14012.18, 1, 0],
            [3, 39, 20, 29, 16219.83, 1, 1],
        ]
    )
    signal = np.array(
        [
            [[3401, 0], [0, 0]],
            [[0, 4961], [0, 0]],
            [[0, 0], [5715, 0]],
            [[0, 0], [0, 6103]],
        ],
        dtype=np.float32,
    )
    df_signal = array_to_dataframe(signal)
    return da.asarray(image), df_coords, df_signal


@pytest.fixture
def data_sequential_chunked(data_sequential):
    image, df_coords, df_signal = data_sequential
    image = image.rechunk({2: 25, 3: 25, 4: 25})
    df_coords.index = [1, 8, 19, 29]
    df_coords.index.name = "feature"
    ddf_array = df2array(df_coords)
    df_signal.index = df_signal.index.map(pd.Series([1, 8, 19, 29]))
    return image, ddf_array, df_signal


def array_to_dataframe(signal):
    signal = xr.DataArray(signal, dims=["feature", "round", "channel"])
    df_signal = signal.to_dataframe(name="signal")
    return df_signal.reset_index(level=["round", "channel"])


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
