"""Algorithms for detecting RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import trackpy as tp

META = dd.utils.make_meta(
    [
        ("z_chunk", np.float32),
        ("y_chunk", np.float32),
        ("x_chunk", np.float32),
        ("mass", np.float32),
        ("z", np.float32),
        ("y", np.float32),
        ("x", np.float32),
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

    # Need pre-overlap chunk size for global coordinates.
    chunk_spatial = np.array(image.chunksize[2:])

    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")

    ddf_all = np.empty(image.numblocks, dtype=object)

    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    for idx, chunk in block_iter_all:
        offsets = np.multiply(idx[2:], chunk_spatial)
        ddf_chunk = dask.delayed(detect_chunk)(
            chunk, diameter, minmass, separation, offsets, depth
        )
        ddf_chunk = dd.from_delayed(ddf_chunk, meta=META)

        ddf_chunk["round_detected"] = np.int8(idx[0])
        ddf_chunk["channel_detected"] = np.int8(idx[1])
        # ddf_chunk["chunk_idx"] = str(idx)

        ddf_all[idx] = ddf_chunk

    # Merge together all detections from every round/channel for a given block
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    for idx in np.ndindex(*ddf_array.shape):
        idx_all = (...,) + idx
        ddf_array[idx] = dd.concat(ddf_all[idx_all].flatten().tolist())

    return ddf_array


def detect_chunk(chunk, diameter, minmass, separation, offsets, depth):
    """Detects dots on a numpy-backed image."""
    frame = tp.locate(
        chunk,
        diameter=diameter,
        minmass=minmass,
        separation=separation,
        engine="numba",
        characterize=False,  # Characterization is time-intensive (I think)
    )

    # If nothing is detected, trackpy generates an empty frame with wrong dtypes,
    # so return a correct one.
    if frame.empty:
        return META

    frame = frame.dropna()

    if depth is not None:
        ddf_spatial = frame[["z", "y", "x"]]
        max_extent = np.subtract(chunk.shape[2:], depth)
        keep = (ddf_spatial >= depth) & (ddf_spatial < max_extent)
        frame = frame[keep.all(axis=1)]
        frame[["z", "y", "x"]] -= depth

    frame = frame.rename(columns={"z": "z_chunk", "y": "y_chunk", "x": "x_chunk"})
    frame[["z", "y", "x"]] = frame[["z_chunk", "y_chunk", "x_chunk"]]
    frame[["z_chunk", "y_chunk", "x_chunk"]] += offsets

    return frame.astype(META.dtypes).sort_values(["z", "y", "x"]).reset_index(drop=True)
