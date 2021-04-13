"""Algorithms for measuring statistics of RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import numpy as np


def measure_signal(image, ddf_array, crop):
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
    image = da.asarray(image).rechunk(
        {0: 1, 1: 1}
    )  # Do each round x channel separately.
    crop = np.asarray(crop)
    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    signal = np.empty(image.numblocks, dtype=object)
    for idx, chunk in block_iter_all:
        ddf = ddf_array[idx[2:]]
        signal_chunk = dask.delayed(measure_chunk)(chunk[0, 0], ddf, crop)
        signal[idx] = da.from_delayed(signal_chunk, shape=(np.nan,), dtype=np.float32)

    result = []
    for idx in np.ndindex(*signal.shape[2:]):
        idx_spatial = (...,) + idx
        signal_spatial = signal[idx_spatial]
        # Multi-dim stack not working, so stack channels and rounds in two steps.
        # https://github.com/dask/dask/issues/7546
        stacked = [da.stack(x, allow_unknown_chunksizes=True) for x in signal_spatial]
        result.append(da.stack(stacked, allow_unknown_chunksizes=True))

    return da.block(result)


def measure_chunk(chunk, frame, crop):
    """Measures statistics of dots in a numpy-based image."""
    signal = np.empty(len(frame.index), dtype=np.float32)
    centers = frame[["z", "y", "x"]].values
    for index, center in enumerate(centers):
        start = center - crop // 2
        end = start + crop
        slices = tuple((s, e) for s, e in zip(start, end))
        signal[index] = np.sum(chunk[slices])
    return signal
