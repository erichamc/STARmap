"""Algorithms for measuring statistics of RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import numpy as np


def measure(image, ddf_array):
    """Measures statistics of dots in a dask-based image.

    Parameters
    ----------
    image : dask.Array with shape (rounds, channels, z, y, x)
        Data array to use for detection
    ddf_array : ndarray of pd.DataFrame
        Array with shape image.numblocks[2:] containing the detections in each spatial chunk in
        chunk-centric coordinates.  Useful for later statistic measurements of detections.

    Returns
    -------
    signal : array of np.float with shape (rounds, channels, num_features)
        Signal measurement for each dot in ddf_array
    """
    signal = np.empty(image.numblocks, dtype=object)

    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())

    for idx, chunk in block_iter_all:
        ddf = ddf_array[idx[2:]]
        signal_chunk = dask.delayed(measure_chunk)(chunk, ddf)
        signal[idx] = da.from_delayed(signal_chunk, shape=(np.nan, ), dtype=np.float32)

    result = []
    for idx in np.ndindex(*signal.shape[2:]):
        idx_spatial = (..., ) + idx
        signal_spatial = signal[idx_spatial]
        # Multi-dim stack not working, so stack channels and rounds in two steps.
        # https://github.com/dask/dask/issues/7546
        stacked = [da.stack(x, allow_unknown_chunksizes=True) for x in signal_spatial]
        result.append(da.stack(stacked, allow_unknown_chunksizes=True))

    return da.block(result)


def measure_chunk(chunk, frame, crop):
    """Measures statistics of dots in a numpy-based image."""
    # TODO: Investigate if transposing chunk will lead to faster summing
    shape = (len(frame.index), ) + chunk.shape[:2]
    signal = np.empty(shape, dtype=np.float32)
    centers = frame[['z', 'y', 'x']].values
    for index, center in enumerate(centers):
        center = np.asarray(center, dtype=np.int64)
        start = center - crop // 2
        end = start + crop
        slices = (..., ) + (tuple(s, e) for s, e in zip(start, end))
        signal[index] = np.sum(chunk[slices], axis=(0, 1, 2))
    return signal
