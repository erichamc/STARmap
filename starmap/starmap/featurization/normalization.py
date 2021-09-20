"""Utilities for normalizing StarMap images for downstream processing."""
import dask
import dask.array as da
import numpy as np

from starmap.utils import random_lib


def normalize(data, channel_ref, subsample=100_000):
    data = da.asarray(data)
    data_subsample = subsample_data(data, subsample)

    values_ref, quantiles_ref = dask.delayed(make_cdf, nout=2)(
        data_subsample[channel_ref]
    )

    data_norm = []
    for chn in range(data.shape[0]):
        if chn == channel_ref:
            data_norm.append(data[chn])
        else:
            values, quantiles = dask.delayed(make_cdf, nout=2)(data_subsample[chn])
            data_norm_chn = data[chn].map_blocks(
                normalize_chunk,
                dtype=data.dtype,
                values=values,
                quantiles=quantiles,
                values_ref=values_ref,
                quantiles_ref=quantiles_ref,
            )
            data_norm.append(data_norm_chn)
    return da.stack(data_norm)


def subsample_data(data, subsample):
    data = data.rechunk({0: 1})  # Chunk each channel separately
    num_chunks = np.prod([len(c) for c in data.chunks[1:]])
    subsample_part = int(np.ceil(subsample / num_chunks))
    data_subsample = data.map_blocks(
        subsample_chunk,
        chunks=(1, 1, 1, 1, subsample_part),
        new_axis=4,
        dtype=data.dtype,
        subsample_part=subsample_part,
    )
    return data_subsample


def subsample_chunk(chunk, subsample_part, block_info=None):
    if subsample_part < chunk.size:
        seed = random_lib.info2seed(block_info, "normalization")
        random_state = np.random.RandomState(seed)
        result = random_state.choice(chunk.ravel(), subsample_part)
    else:
        result = chunk
    return result.reshape((1, 1, 1, 1, -1))


def make_cdf(chunk):
    values, counts = np.unique(chunk, return_counts=True)
    quantiles = np.cumsum(counts) / chunk.size
    return values, quantiles


def normalize_chunk(data, values, quantiles, values_ref, quantiles_ref):
    low = values_ref[0]
    high = values_ref[-1]
    mapping = np.interp(quantiles, quantiles_ref, values_ref, left=low, right=high)
    return np.interp(data, values, mapping, left=low, right=high).astype(data.dtype)
