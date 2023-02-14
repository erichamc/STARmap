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
        ("in_round_detected", np.bool_),
        ("in_channel_detected", np.bool_),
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

    image = da.asarray(image).rechunk({0: 1, 1: -1})

    slices_orig = da.core.slices_from_chunks(image.chunks)
    offsets = [tuple(c.start for c in aslice[2:]) for aslice in slices_orig]

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    crop = np.asarray(crop)

    indices = np.ndindex(*image.numblocks)
    chunks = image.blocks.ravel()

    signal = []
    for idx_chunk, chunk, offset in zip(indices, chunks, offsets):
        rnd = idx_chunk[0]
        ddf = ddf_array[idx_chunk[2:]]
        ddf_signal_chunk = dask.delayed(measure_chunk)(
            chunk, ddf, crop, depth, rnd, offset
        )
        signal.append(ddf_signal_chunk)

    return dd.from_delayed(signal, meta=META)

def measure_signal_fov(image, ddf_array, crop, depth=None):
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
    #assert image.numblocks[2:] == ddf_array.shape

    image = da.asarray(image).rechunk({0: 1, 1: 1})

    slices_orig = da.core.slices_from_chunks(image.chunks)
    offsets = [tuple(c.start for c in aslice[2:]) for aslice in slices_orig]

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    crop = np.asarray(crop)

    indices = np.ndindex(*image.numblocks)
    chunks = image.blocks.ravel()

    signal = []
    for idx_chunk, chunk, offset in zip(indices, chunks, offsets):
        rnd = idx_chunk[0]
        channel = idx_chunk[1]
        ddf = ddf_array#ddf_array[idx_chunk[2:]]
        ddf_signal_chunk = dask.delayed(measure_fov)(
            chunk, ddf, crop, depth, rnd, offset, channel
        )
        signal.append(ddf_signal_chunk)

    return dd.from_delayed(signal, meta=META)


def measure_chunk(chunk, df, crop, depth, rnd, offset):
    """Measures statistics of dots in a numpy-based image."""
    assert chunk.shape[0] == 1

    centers = df[["z", "y", "x"]].values - offset
    if depth is not None:
        centers = centers + depth

    num_features = len(df.index)
    num_channels = chunk.shape[1]
    signal_shape = (num_features, num_channels)
    signal = np.empty(signal_shape, dtype=np.float32)

    for index, center in enumerate(centers):
        start = (center - crop // 2).astype(np.int64)
        end = (start + crop).astype(np.int64)
        slices_spatial = tuple(slice(s, e) for s, e in zip(start, end))
        slices = (slice(None), slice(None)) + slices_spatial
        signal[index] = np.sum(chunk[slices], axis=(2, 3, 4))

    idx = np.repeat(df.index, num_channels)
    round_detected = np.repeat(df["round_detected"], num_channels)
    in_round_detected = round_detected == rnd
    channel = np.tile(range(num_channels), num_features)
    channel_detected = np.repeat(df["channel_detected"], num_channels)
    in_channel_detected = channel_detected == channel
    signal = signal.flatten()

    df_signal = pd.DataFrame(
        {
            "round": rnd,
            "channel": channel,
            "in_round_detected": in_round_detected,
            "in_channel_detected": in_channel_detected,
            "signal": signal,
        },
        index=idx,
    )
    df_signal.index.name = df.index.name
    return df_signal.astype(META.dtypes)

def measure_fov(chunk, df, crop, depth, rnd, offset, channel):
    """Measures statistics of dots in a numpy-based image."""
    assert chunk.shape[0] == 1

    centers = df[["z", "y", "x"]].values - offset
    if depth is not None:
        centers = centers + depth

    num_features = len(df.index)
    num_channels = chunk.shape[1]
    signal_shape = (num_features, num_channels)
    signal = np.empty(signal_shape, dtype=np.float32)

    for index, center in enumerate(centers):
        start = (center - crop // 2).astype(np.int64)
        end = (start + crop).astype(np.int64)
        slices_spatial = tuple(slice(s, e) for s, e in zip(start, end))
        slices = (slice(None), slice(None)) + slices_spatial
        signal[index] = np.sum(chunk[slices], axis=(2, 3, 4))

    idx = np.repeat(df.index, num_channels)
    round_detected = np.repeat(df["round_detected"], num_channels)
    in_round_detected = round_detected == rnd
    #channel = np.tile(range(num_channels), num_features)
    channel_detected = np.repeat(df["channel_detected"], num_channels)
    in_channel_detected = channel_detected == channel
    signal = signal.flatten()

    df_signal = pd.DataFrame(
        {
            "round": rnd,
            "channel": channel,
            "in_round_detected": in_round_detected,
            "in_channel_detected": in_channel_detected,
            "signal": signal,
        },
        index=idx,
    )
    df_signal.index.name = df.index.name
    return df_signal.astype(META.dtypes)