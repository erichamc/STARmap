"""Algorithms for detecting RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import trackpy as tp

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
    ddf_chunk : ndarray of pd.DataFrame
        Array with shape image.numblocks[2:] containing the detections in each chunk in
        chunk-centric coordinates.  Useful for later statistic measurements of detections.
    ddf_result : pd.DataFrame
        Full DataFrame of all detections in global coordinates.
    """
    assert image.ndim == 5
    image = image.rechunk({0: 1, 1: 1})

    if depth is not None:
        assert len(depth) == 3
        depth = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth, boundary="reflect")

    chunk_spatial = np.array(image.chunksize[2:])

    ddf_all = np.empty(image.numblocks, dtype=object)

    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    for idx, chunk in block_iter_all:
        ddf_chunk = dask.delayed(detect_chunk)(chunk, diameter, minmass, separation)
        ddf_chunk = dd.from_delayed(ddf_chunk, meta=META)

        if depth is not None:
            ddf_spatial = ddf_chunk[["z", "y", "x"]]
            keep = (ddf_spatial >= depth) & (ddf_spatial < (chunk_spatial - depth))
            ddf_chunk = ddf_chunk[keep.all(axis=1)]

        ddf_chunk["round_detected"] = np.int8(idx[0])
        ddf_chunk["channel_detected"] = np.int8(idx[1])
        ddf_chunk[["z_chunk", "y_chunk", "x_chunk"]] = ddf_chunk[["z", "y", "x"]]

        offsets = np.multiply(idx[2:], chunk_spatial)
        if depth is not None:
            offsets -= depth
        ddf_chunk[["z", "y", "x"]] += offsets.astype(np.float32)

        ddf_all[idx] = ddf_chunk

    # Merge together all detections from every round/channel for a given block
    ddf_merged = np.empty(image.numblocks[2:], dtype=object)
    for idx in np.ndindex(*ddf_merged.shape):
        idx_all = (...,) + idx
        ddf_merged[idx] = dd.concat(ddf_all[idx_all].flatten().tolist())

    return ddf_merged


def detect_chunk(chunk, diameter, minmass, separation):
    """Detects dots on a numpy-backed image."""
    frame = tp.locate(
        chunk,
        diameter=diameter,
        minmass=minmass,
        separation=separation,
        engine="numba",
        characterize=False,  # Characterization is time-intensive (I think)
    )
    if frame.empty:
        return META
    return frame.dropna().astype(META.dtypes).sort_values(["z", "y", "x"])
