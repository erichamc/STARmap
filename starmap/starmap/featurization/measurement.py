"""Algorithms for measuring statistics of RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd

META = dd.utils.make_meta(
    [
        ("round", np.int8),
        ("channel", np.int8),
        ("signal", np.float32),
    ],
    index=pd.Int64Index([0], name="feature"),
)


def measure_signal(image, ddf_array, crop, depth=None):
    """Measures statistics of dots in a dask-based image.

    Parameters
    ----------
    image: dask.Array with shape (rounds, channels, z, y, x)
        Data array to use for detection
    ddf_array: ndarray of dask.DataFrame
        Array with shape image.numblocks[2:] containing the detections in each spatial chunk in
        chunk-centric coordinates.  Useful for later statistic measurements of detections.
    crop: int sequence of size 3
        Area around each detection to use for measuring signal
    depth : int sequence of size 3
        Size of neighboring tiles to consider when detecting the extent of dots.

    Returns
    -------
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    """
    assert image.numblocks[2:] == ddf_array.shape

    image = da.asarray(image).rechunk({0: 1, 1: 1})
    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    crop = np.asarray(crop)
    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    signal = []
    for idx_chunk, chunk in block_iter_all:
        ddf = ddf_array[idx_chunk[2:]]
        chunk = chunk.squeeze(axis=(0, 1))
        ddf_signal_chunk = dask.delayed(measure_chunk)(
            chunk, ddf, crop, depth, idx_chunk
        )
        signal.append(ddf_signal_chunk)

    return dd.from_delayed(signal, meta=META)


def measure_chunk(chunk, df, crop, depth, idx_chunk):
    """Measures statistics of dots in a numpy-based image."""
    signal = np.empty(len(df.index), dtype=np.float32)

    if depth is None:
        offsets = np.multiply(idx_chunk[2:], chunk.shape)
    else:
        chunk_shape = chunk.shape - 2 * np.array(depth)
        offsets = np.multiply(idx_chunk[2:], chunk_shape) - depth

    centers = df[["z", "y", "x"]].values - offsets

    for index, center in enumerate(centers):
        start = (center - crop // 2).astype(np.int64)
        end = (start + crop).astype(np.int64)
        slices = tuple(slice(s, e) for s, e in zip(start, end))
        signal[index] = np.sum(chunk[slices])

    return pd.DataFrame(
        {
            "round": np.int8(idx_chunk[0]),
            "channel": np.int8(idx_chunk[1]),
            "signal": signal,
        },
        index=df.index,
    )
