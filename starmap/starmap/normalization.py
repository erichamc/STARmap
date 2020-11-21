"""Utilities for normalizing StarMap images for downstream processing."""
import dask
import dask.array as da
import numpy as np
import xarray as xr


def normalize_arr(data_reg, base_channel):

    # Get the actual index of the channel in the data array.  (Channels can be out of order)
    channel_idx_tuple = np.where(data_reg['channel'] == base_channel)
    channel_idx = channel_idx_tuple[0].item()

    # Normalize using the underlying dask array.
    data_da = da.asarray(data_reg.squeeze('round'))
    data_norm = normalize_stack(data_da, channel_idx)
    data_norm = data_norm[None]  # Add back in the round coordinate

    # Reconstitute the xarray DataArray
    return xr.DataArray(data_norm, dims=data_reg.dims, coords=data_reg.coords, attrs=data_reg.attrs, name=data_reg.name)


def normalize_stack(data, channel_idx, subsample=100_000):
    data = da.asarray(data)

    reference = data[channel_idx]
    values_ref, quantiles_ref = make_cdf(reference, subsample)

    data_norm = []
    for idx, data_idx in enumerate(data):
        if idx == channel_idx:
            data_norm.append(data_idx)
        else:
            values_idx, quantiles_idx = make_cdf(data_idx, subsample)
            data_norm_idx = data_idx.map_blocks(normalize_chunk,
                                                dtype=data_idx.dtype,
                                                values=values_idx,
                                                quantiles=quantiles_idx,
                                                values_ref=values_ref,
                                                quantiles_ref=quantiles_ref)
            data_norm.append(data_norm_idx)
    return np.stack(data_norm)


def normalize(image, reference, subsample=100_000):
    image = da.asarray(image)
    reference = da.asarray(reference)

    values_img, quantiles_img = make_cdf(image, subsample)
    values_ref, quantiles_ref = make_cdf(reference, subsample)

    return image.map_blocks(normalize_chunk,
                            dtype=image.dtype,
                            values=values_img,
                            quantiles=quantiles_img,
                            values_ref=values_ref,
                            quantiles_ref=quantiles_ref)


def normalize_chunk(data, values, quantiles, values_ref, quantiles_ref, seed=None):
    low = values_ref[0]
    high = values_ref[-1]

    mapping = np.interp(quantiles, quantiles_ref, values_ref, left=low, right=high)
    return np.interp(data, values, mapping, left=low, right=high).astype(data.dtype)


def make_cdf(data, subsample):
    # A transpose is done here which removes bottlenecks in ravel that are caused with
    # arrays which are chunked on right-most indices.  The transpose has no effect on
    # the random choice, so is safe to do here.
    if subsample < data.size:
        data_sampled = da.random.choice(data.T.ravel(), subsample, replace=False)
    else:
        data_sampled = data.T.ravel()

    values, counts = dask.delayed(np.unique, nout=2)(data_sampled, return_counts=True)
    values = da.from_delayed(values, (np.nan, ), dtype=data.dtype)
    counts = da.from_delayed(counts, (np.nan, ), dtype=np.intp)
    quantiles = da.cumsum(counts) / data_sampled.size
    return values, quantiles
