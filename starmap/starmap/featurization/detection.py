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

    slices_orig = da.core.slices_from_chunks(image.chunks)
    offsets = [tuple(c.start for c in aslice[2:]) for aslice in slices_orig]

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    indices = np.ndindex(*image.numblocks)

    chunks = image.blocks.ravel()

    total_blocks = np.prod(image.numblocks)
    shift = int(np.ceil(np.log2(total_blocks)))

    ddf_all = np.empty(image.numblocks, dtype=object)
    for idx_chunk, chunk, offset in zip(indices, chunks, offsets):
        rnd = idx_chunk[0]
        block_index = np.ravel_multi_index(idx_chunk, image.numblocks)
        ddf_delayed = dask.delayed(detect_features_chunk)(
            chunk, diameter, minmass, separation, depth, offset, rnd, shift, block_index
        )
        ddf_all[idx_chunk] = ddf_delayed

    # Merge together all detections from every round for a given block
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    for idx_spatial in np.ndindex(*ddf_array.shape):
        idx_all = (...,) + idx_spatial
        ddf = dd.from_delayed(ddf_all[idx_all].flatten().tolist(), meta=META)
        # Make a single partition per spatial block:
        # - Downstream code operates per-block
        # - Aligns dataframe partitions with gene call array blocks
        # - Minimizes number of files when doing output
        ddf_array[idx_spatial] = ddf.repartition(npartitions=1)

    return ddf_array


def detect_features_chunk(
    chunk, diameter, minmass, separation, depth, offset, rnd, shift, block_index
):
    df = []
    # Handle edge case of single remaining z slice in chunk:
    if chunk.shape[2]==1:
        _diameter = diameter[1:] # trim z off and do 2D detection
        _separation = separation[1:]
        if depth is not None:
            _depth = depth[1:]
        else:
            _depth = depth

    for channel in range(chunk.shape[1]):
        
        chunk_channel = chunk[:, channel]
        if chunk.shape[2]==1:
            df_cc = detect_features_chunk_channel(
                chunk_channel, _diameter, minmass[channel], _separation, _depth
            )
        else:
            df_cc = detect_features_chunk_channel(
                chunk_channel, diameter, minmass[channel], separation, depth
            )
        df_cc["channel_detected"] = channel
        df.append(df_cc)
    df = pd.concat(df)

    # Need to filter out detections in the overlap-borders.
    if depth is not None:
        df[["z", "y", "x"]] -= depth
        chunk_shape_spatial = np.asarray(chunk.shape[2:]) - 2 * np.asarray(depth)
        keep = (df[["z", "y", "x"]] > 0) & (df[["z", "y", "x"]] < chunk_shape_spatial)
        df = df[keep.all(axis=1)]
        if df.empty:
            return META.copy()

    df = df.sort_values(["z", "y", "x"])
    df[["z", "y", "x"]] += offset
    df["round_detected"] = rnd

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
        if "z" not in df.columns:
            df["z"] = 0. # add z column to resulting df
            df = df[["z", "y", "x", "mass"]] # reorder columns

    # If nothing is detected, trackpy generates an empty frame with wrong dtypes,
    # so return an (empty) frame with correct metadata.
    df = df.dropna()
    if df.empty:
        return META_CHAN_CHUNK.copy()

    df.index.name = "feature"
    return df.astype(META_CHAN_CHUNK.dtypes)

def deduplicate_sequential_features(df, search_radius, intensity_ratio):
    """ Removes features that are residual signal from round to round.
    Uses Trackpy's link function to identify persistent features and
    keeps only the one in the first-detected round, subject to intensity-ratio
    criteria (expecting that persistent features should be dimmer). 
    """

    # per channel
    ## df_linked = tp.link...
    ## duplicates = df_linked.duplicated(keep=False, subset="particle")
    ## grouped = sorted_df_linked[duplicates.sort(column="round_detected")].groupby("particle")
    ## true_duplicates = grouped.apply(lambda x: x.iloc[0]["mass"]/x.iloc[1]["mass"] > intensity_ratio).index.values
    ## df_linked.loc[df_linked["particle"].isin(true_duplicates) & ...not the first occurrence]
    ## duplicates = duplicates.loc[duplicates["particle"].isin(true_duplicates)].duplicated(keep=, subset="particle")