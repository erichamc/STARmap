"""Algorithms for detecting RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import trackpy as tp

IGNORE_TRACKPY_WARNINGS = {
    "All local maxima were in the margins.",
    "Image is completely black.",
}

SEQUENTIAL_INDICES = False

META = dd.utils.make_meta(
    [
        ("z", np.float32),
        ("y", np.float32),
        ("x", np.float32),
        ("mass", np.float32),
    ]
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
        Array with shape image.numblocks[2:] containing the detections in each chunk.
    """
    assert image.ndim == 5
    image = da.asarray(image).rechunk({0: 1, 1: 1})

    chunk_spatial_orig = np.array(image.chunksize[2:])

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    ddf_all = np.empty(image.numblocks, dtype=object)
    total = None
    block_iter = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    for idx, chunk in block_iter:
        ddf_chunk, num = detect_chunk_delayed(
            chunk, diameter, minmass, separation, depth
        )
        ddf_chunk["round_detected"] = np.int8(idx[0])
        ddf_chunk["channel_detected"] = np.int8(idx[1])

        ddf_chunk[["z_chunk", "y_chunk", "x_chunk"]] = ddf_chunk[["z", "y", "x"]]
        offsets = np.multiply(idx[2:], chunk_spatial_orig).astype(np.float32)
        ddf_chunk[["z", "y", "x"]] += offsets

        if SEQUENTIAL_INDICES:
            if total is None:
                total = num
            else:
                ddf_chunk.index += total
                total += num
        else:
            ddf_chunk.index += np.ravel_multi_index(idx, image.numblocks) << 32

        ddf_all[idx] = ddf_chunk

    # Merge together all detections from every round/channel for a given block
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    for idx in np.ndindex(*ddf_array.shape):
        idx_all = (...,) + idx
        ddf = dd.concat(ddf_all[idx_all].flatten().tolist())
        # Make a single partition per block:
        # - Downstream code operates per-block
        # - Aligns dataframe partitions with gene call array blocks
        # - Minimizes number of files when doing output
        ddf = ddf.repartition(npartitions=1)
        ddf_array[idx] = ddf

    return ddf_array


def detect_chunk_delayed(chunk, diameter, minmass, separation, depth):
    ddf_delayed, num_delayed = dask.delayed(detect_chunk, nout=2)(
        chunk, diameter, minmass, separation, depth
    )
    ddf = dd.from_delayed(ddf_delayed, meta=META)
    num = dask.array.from_delayed(num_delayed, shape=(), dtype=np.int64)
    return ddf, num


def detect_chunk(chunk, diameter, minmass, separation, depth):
    """Detects dots on a numpy-backed image."""
    import warnings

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
        return META, 0

    df = df.dropna()

    # Need to filter out detections in the overlap-borders so that the reset_index
    # creates an index that is correctly numbered.
    if depth is not None:
        ddf_spatial = df[["z", "y", "x"]]
        max_extent = np.subtract(chunk.shape[2:], depth)
        keep = (ddf_spatial >= depth) & (ddf_spatial < max_extent)
        df = df[keep.all(axis=1)]
        df[["z", "y", "x"]] -= depth

    df = df.sort_values(["z", "y", "x"])
    df = df.reset_index(drop=True)

    return df.astype(META.dtypes), len(df.index)
