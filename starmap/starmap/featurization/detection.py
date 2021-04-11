"""Algorithms for detecting RNA dots in a multi-round, multi-channel image."""

import dask
import dask.dataframe as dd
import numpy as np
import trackpy as tp


def detect(image, diameter, minmass, separation, depth=0):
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
    separation : int tuple of size 3
        Minimum separation required between neighboring dots.
    depth : int tuple of size 3
        Size of neighboring tiles to consider when detecting the extent of dots.

    Returns
    -------
    ddf_chunk : ndarray of pd.DataFrame
        Array with shape image.numblocks[2:] containing the detections in each chunk in
        chunk-centric coordinates.  Useful for later statistic measurements of detections.
    ddf_result : pd.DataFrame
        Full DataFrame of all detections in global coordinates.
    """
    image = image.rechunk({0: 1, 1: 1})

    ddf_orig = np.empty(image.numblocks, dtype=object)
    meta = dd.utils.make_meta(detect_meta)

    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    for idx, chunk in block_iter_all:
        ddf_detect = dask.delayed(detect_chunk)(chunk, diameter, minmass, separation)
        ddf_detect = dd.from_delayed(ddf_detect, meta=meta)
        ddf_detect['round_detected'] = np.int8(idx[0])
        ddf_detect['channel_detected'] = np.int8(idx[1])
        ddf_orig[idx] = ddf_detect

    chunk_spatial = np.array(image.chunksize[2:])
    blocks_spatial = image.numblocks[2:]

    # The internal dataframe uses chunk-centric coordinates.  The result
    # dataframe is in global coordinates.
    ddf_chunk = np.empty(blocks_spatial, dtype=object)
    ddf_global = np.empty(blocks_spatial, dtype=object)

    # Merge together all detections from every round/channel for a given block
    for idx in np.ndindex(*blocks_spatial):
        idx_spatial = (..., ) + idx
        ddf_merged = dd.concat(ddf_orig[idx_spatial].flatten().tolist())

        # Remove detections centered in the overlap regions.
        ddf_spatial = ddf_merged[['z', 'y', 'x']]
        keep = (ddf_spatial >= depth) & (ddf_spatial < (chunk_spatial - depth))
        ddf_merged = ddf_merged[keep.all(axis=1)]

        ddf_chunk[idx] = ddf_merged

        # Final results are in the global coordinates.
        offsets = np.multiply(idx, chunk_spatial)
        ddf_adjusted = ddf_merged.copy()
        ddf_adjusted[['z', 'y', 'x']] += (offsets - depth)
        ddf_global[idx] = ddf_adjusted

    ddf_result = dd.concat(ddf_global.flatten().tolist())

    return ddf_chunk, ddf_result


detect_meta = [('z', np.float32), ('y', np.float32), ('x', np.float32), ('mass', np.float32)]


def detect_chunk(chunk, diameter, minmass, separation):
    """Detects dots on a numpy-backed image."""
    df_detect = tp.batch(
        chunk,
        diameter=diameter,
        minmass=minmass,
        processes=1,  # Default is 1, but adding it so it is explicitly clear: must be single-threaded for dask.
        separation=separation,
        engine='numba',
        characterize=False,  # Characterization is time-intensive (I think)
    )
    return df_detect.dropna().astype(dict(detect_meta))
