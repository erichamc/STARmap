"""Algorithms for detecting RNA dots in a multi-round, multi-channel image."""
import warnings

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import trackpy as tp

IGNORE_TRACKPY_WARNINGS = {
    "All local maxima were in the margins.",
    "Image is completely black.",
}

META = dd.utils.make_meta(
    [
        ("z", np.float32),
        ("y", np.float32),
        ("x", np.float32),
        ("mass", np.float32),
        ("channel_detected", np.int8),
        ("round_detected", np.int8),
    ],
    index=pd.Int64Index([0], name="feature"),
)

META_CHAN_CHUNK = dd.utils.make_meta(
    [
        ("z", np.float32),
        ("y", np.float32),
        ("x", np.float32),
        ("mass", np.float32),
    ],
    index=pd.Int64Index([0], name="feature"),
)


def detect_features(image, diameter, minmass, separation, depth=None):
    """Detect dots in a dask.array backed image.

    Parameters
    ----------
    image : dask.Array with shape (rounds, channels, z, y, x)
        Data array to use for detection
    diameter : int tuple of size 3
        Approximate size of the dots to detect.
    minmass : int
        Minimum "mass" (intensity) of dots.  Depends a lot on the SNR, so may be channel dependent.
        Should be set to eliminate a lot of noise, but not to high to cut into signal.
    separation : int sequence of size 3
        Minimum separation required between neighboring dots.
    depth : int sequence of size 3
        Size of neighboring tiles to consider when detecting the extent of dots.

    Returns
    -------
    ddf_array : ndarray of pd.DataFrame
        Coordinate information about detected dots.
        Array of dataframes with shape image.numblocks[2:] containing the detections in each chunk.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    """
    assert image.ndim == 5
    image = da.asarray(image).rechunk({0: 1, 1: -1})

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    ddf_all = np.empty(image.numblocks, dtype=object)
    block_iter = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    for idx_chunk, chunk in block_iter:
        ddf_delayed = dask.delayed(detect_features_chunk)(
            chunk,
            diameter,
            minmass,
            separation,
            depth,
            idx_chunk,
            image.numblocks,
        )
        ddf_all[idx_chunk] = dd.from_delayed(ddf_delayed, meta=META)

    # Merge together all detections from every round for a given block
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    for idx_spatial in np.ndindex(*ddf_array.shape):
        idx_all = (...,) + idx_spatial
        ddf = dd.concat(ddf_all[idx_all].flatten().tolist())
        # Make a single partition per spatial block:
        # - Downstream code operates per-block
        # - Aligns dataframe partitions with gene call array blocks
        # - Minimizes number of files when doing output
        ddf_array[idx_spatial] = ddf.repartition(npartitions=1)

    return ddf_array


def detect_features_chunk(
    chunk, diameter, minmass, separation, depth, idx_chunk, num_blocks
):
    df = []
    for channel in range(chunk.shape[1]):
        chunk_channel = chunk[:, channel]
        df_cc = detect_features_chunk_channel(
            chunk_channel, diameter, minmass, separation, depth
        )
        df_cc["channel_detected"] = channel
        df.append(df_cc)
    df = pd.concat(df)

    chunk_shape_spatial = np.asarray(chunk.shape[2:])

    # Need to filter out detections in the overlap-borders.
    if depth is not None:
        chunk_shape_spatial -= 2 * np.asarray(depth)
        df[["z", "y", "x"]] -= depth

        ddf_spatial = df[["z", "y", "x"]]
        keep = (ddf_spatial > 0) & (ddf_spatial < chunk_shape_spatial)
        df = df[keep.all(axis=1)]

        if df.empty:
            return META

    df = df.sort_values(["z", "y", "x"])
    df[["z", "y", "x"]] += np.multiply(idx_chunk[2:], chunk_shape_spatial)
    df["round_detected"] = idx_chunk[0]

    total_blocks = np.prod(num_blocks)
    shift = int(np.ceil(np.log2(total_blocks)))
    block_index = np.ravel_multi_index(idx_chunk, num_blocks)

    df = df.reset_index(drop=True)
    df.index = (df.index.values << shift) + block_index
    df.index.name = "feature"

    return df.astype(META.dtypes)


def detect_features_chunk_channel(chunk, diameter, minmass, separation, depth):
    """Detects dots on a numpy-backed image."""
    with warnings.catch_warnings():
        for msg in IGNORE_TRACKPY_WARNINGS:
            warnings.filterwarnings(
                action="ignore",
                category=UserWarning,
                message=msg,
                module="trackpy.find",
            )
        df = tp.locate(
            chunk,
            diameter=diameter,
            minmass=minmass,
            separation=separation,
            engine="numba",
            characterize=False,  # Characterization is time-intensive (I think)
        )

    # If nothing is detected, trackpy generates an empty frame with wrong dtypes,
    # so return an (empty) frame with correct metadata.
    if df.empty:
        return META_CHAN_CHUNK.copy()

    df = df.dropna()
    if df.empty:
        return META_CHAN_CHUNK.copy()

    df.index.name = "feature"
    return df.astype(META_CHAN_CHUNK.dtypes)
