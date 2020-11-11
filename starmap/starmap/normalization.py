"""Utilities for normalizing StarMap images for downstream processing."""
import dask.array as da
import numpy as np
import xarray as xr

from starmap import dask_image_histogram_matching


def normalize(data, normalize_channel_base):
    """Normalize all channels of one StarMap round to a particular channel."""
    data_base = data.sel(channel=normalize_channel_base)
    data_base_arr = da.asarray(data_base)

    result = []
    for channel in np.unique(data.coords['channel']):
        data_channel = data.sel(channel=channel)
        if channel == normalize_channel_base:
            result.append(data_channel)
        else:
            data_channel_arr = da.asarray(data_channel)
            data_matched_arr = dask_image_histogram_matching.match_histograms(data_channel_arr,
                                                                              data_base_arr,
                                                                              dtype=data_channel_arr.dtype)
            data_matched = xr.DataArray(data_matched_arr,
                                        dims=data_channel.dims,
                                        coords=data_channel.coords,
                                        name=data_channel.name,
                                        attrs=data_channel.attrs)
            result.append(data_matched)

    # Need coords='all' argument because encoding is not unique and will not be concatenated since it
    # is a scalar.
    result = xr.concat(result, dim='channel', coords='all')
    return result.transpose('round', 'channel', ...)
