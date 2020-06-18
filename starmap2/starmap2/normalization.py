"""Utilities for normalizing StarMap images for downstream processing."""
import dask.array as da
import numpy as np
import xarray as xr

from starmap2 import dask_image_histogram_matching


def normalize(data, normalize_channel_base):
    """Normalize all channels of one StarMap round to a particular channel."""
    rounds = np.unique(data.coords['round'])
    if len(rounds) != 1:
        raise ValueError('Normalization is within single round.  Multiple rounds given: %s' % rounds)

    data_base = data.sel(channel=normalize_channel_base)
    data_base_arr = da.asarray(data_base)

    channels = np.unique(data.coords['channel'])
    results = []
    for channel in channels:
        data_channel = data.sel(channel=channel)
        if channel == normalize_channel_base:
            results.append(data_channel)
        else:
            data_channel_arr = da.asarray(data_channel)
            data_matched_arr = dask_image_histogram_matching.match_histograms(data_channel_arr, data_base_arr)
            data_matched = xr.DataArray(data_matched_arr,
                                        dims=data_channel.dims,
                                        coords=data_channel.coords,
                                        name=data_channel.name,
                                        attrs=data_channel.attrs)
            results.append(data_matched)

    return xr.concat(results, dim='channel').stack(volume=('round', 'channel')).transpose('volume', ...)
