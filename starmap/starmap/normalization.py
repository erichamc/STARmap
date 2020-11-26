"""Utilities for normalizing StarMap images for downstream processing."""
import dask
import dask.array as da
import numpy as np
import xarray as xr

from starmap import random_utils


def normalize_arr(data_reg, base_channel, subsample=100_000):

    assert data_reg.dims == ('round', 'channel', 'z', 'y', 'x')
    assert len(data_reg['round']) == 1

    # Get the actual index of the channel in the data array.  (Channels can be out of order)
    channel_idx_tuple = np.where(data_reg['channel'] == base_channel)
    channel_idx = channel_idx_tuple[0].item()

    # Normalize using the underlying dask array.
    data_da = da.asarray(data_reg)
    data_norm = normalize_stack(data_da, channel_idx, subsample)

    # Reconstitute the xarray DataArray
    return xr.DataArray(data_norm, dims=data_reg.dims, coords=data_reg.coords, attrs=data_reg.attrs, name=data_reg.name)


def normalize_stack(data, channel_ref, subsample=100_000):
    assert data.ndim == 5

    data_subsample = subsample_stack(data, subsample)

    data_norm = []
    for rnd in range(data.shape[0]):
        values_ref, quantiles_ref = dask.delayed(make_cdf, nout=2)(data_subsample[rnd, channel_ref])
        data_rnd = []
        for chn in range(data.shape[1]):
            if chn == channel_ref:
                data_rnd.append(data[rnd, chn])
            else:
                values, quantiles = dask.delayed(make_cdf, nout=2)(data_subsample[rnd, chn])
                data_norm_chn = data[rnd, chn].map_blocks(normalize_chunk,
                                                          dtype=data.dtype,
                                                          values=values,
                                                          quantiles=quantiles,
                                                          values_ref=values_ref,
                                                          quantiles_ref=quantiles_ref)
                data_rnd.append(data_norm_chn)
        data_norm.append(da.stack(data_rnd))
    return da.stack(data_norm)


def subsample_stack(data, subsample):
    data = data.rechunk({0: 1, 1: 1})  # Chunk each round and channel separately
    num_chunks = np.prod([len(c) for c in data.chunks[2:]])
    subsample_part = int(np.ceil(subsample / num_chunks))
    data_subsample = data.map_blocks(subsample_chunk,
                                     chunks=(1, 1, 1, 1, 1, subsample_part),
                                     new_axis=5,
                                     subsample_part=subsample_part,
                                     dtype=data.dtype)
    return data_subsample


def subsample_chunk(chunk, subsample_part, block_info=None):
    if subsample_part < chunk.size:
        seed = random_utils.info2seed(block_info) if block_info else 0
        random_state = np.random.RandomState(seed)  # pylint: disable=no-member
        result = random_state.choice(chunk.ravel(), subsample_part)
    else:
        result = chunk
    return result.reshape((1, 1, 1, 1, 1, -1))


def make_cdf(chunk):
    values, counts = np.unique(chunk, return_counts=True)
    quantiles = np.cumsum(counts) / chunk.size
    return values, quantiles


def normalize_chunk(data, values, quantiles, values_ref, quantiles_ref):
    low = values_ref[0]
    high = values_ref[-1]
    mapping = np.interp(quantiles, quantiles_ref, values_ref, left=low, right=high)
    return np.interp(data, values, mapping, left=low, right=high).astype(data.dtype)
