"""Algorithms for measuring statistics of RNA dots in a multi-round, multi-channel image."""

import dask
import dask.array as da
import numpy as np


def measure_signal(image, ddf_array, crop, depth=None):
    """Measures statistics of dots in a dask-based image.

    Parameters
    ----------
    image: dask.Array with shape (rounds, channels, z, y, x)
        Data array to use for detection
    ddf_array: ndarray of pd.DataFrame
        Array with shape image.numblocks[2:] containing the detections in each spatial chunk in
        chunk-centric coordinates.  Useful for later statistic measurements of detections.
    crop: int sequence of size 3
        Area around each detection to use for measuring signal
    depth : int sequence of size 3
        Size of neighboring tiles to consider when detecting the extent of dots.

    Returns
    -------
    signal : array of np.float with shape (rounds, channels, num_features)
        Signal measurement for each dot in ddf_array
    """
    assert image.numblocks[2:] == ddf_array.shape

    image = da.asarray(image).rechunk({0: 1, 1: 1})
    if depth is not None:
        assert len(depth) == 3
        depth_overlap = (0, 0) + tuple(depth)
        image = da.overlap.overlap(image, depth=depth_overlap, boundary="reflect")
        depth32 = np.asarray(depth, dtype=np.float32)

        def add_depth(ddf):
            ddf = ddf.copy()
            ddf[["z_chunk", "y_chunk", "x_chunk"]] += depth32
            return ddf

        ddf_array = np.vectorize(add_depth, otypes=[object])(ddf_array)

    crop = np.asarray(crop)
    block_iter_all = zip(np.ndindex(*image.numblocks), image.to_delayed().flatten())
    signal = np.empty(image.numblocks, dtype=object)
    for idx, chunk in block_iter_all:
        ddf = ddf_array[idx[2:]]
        chunk = chunk.squeeze(axis=(0, 1))
        signal_chunk = dask.delayed(measure_chunk)(chunk, ddf, crop, idx)
        signal[idx] = da.from_delayed(signal_chunk, shape=(np.nan,), dtype=np.float32)

    result = []
    for idx in np.ndindex(*signal.shape[2:]):
        idx_spatial = (...,) + idx
        signal_spatial = signal[idx_spatial].tolist()
        # Multi-dim stack not working, so stack channels and rounds in two steps.
        # https://github.com/dask/dask/issues/7546
        stacked = [da.stack(x, allow_unknown_chunksizes=True) for x in signal_spatial]
        result.append(da.stack(stacked, allow_unknown_chunksizes=True))

    result = da.block(result)
    return da.moveaxis(result, 2, 0)


def measure_chunk(chunk, frame, crop, idx):
    """Measures statistics of dots in a numpy-based image."""
    signal = np.empty(len(frame.index), dtype=np.float32)
    centers = frame[["z_chunk", "y_chunk", "x_chunk"]].values
    for index, center in enumerate(centers):
        start = (center - crop // 2).astype(np.int64)
        end = (start + crop).astype(np.int64)
        slices = tuple(slice(s, e) for s, e in zip(start, end))
        signal[index] = np.sum(chunk[slices])
    return signal
