"""Utilities for normalizing StarMap images for downstream processing."""
import dask.array as da
import numpy as np
import xarray as xr

from starmap import dask_image_histogram_matching


def normalize(data, normalize_channel_base):
    """Normalize all channels of one StarMap round to a particular channel."""
    results = []
    for rnd in np.unique(data.coords['round']):
        data_rnd = data.sel(round=rnd)

        data_base = data_rnd.sel(channel=normalize_channel_base)
        data_base_arr = da.asarray(data_base)

        results_rnd = []
        for channel in np.unique(data.coords['channel']):
            data_channel = data_rnd.sel(channel=channel)
            if channel == normalize_channel_base:
                results_rnd.append(data_channel)
            else:
                data_channel_arr = da.asarray(data_channel)
                data_matched_arr = dask_image_histogram_matching.match_histograms(data_channel_arr, data_base_arr)
                data_matched_arr = data_matched_arr.astype(np.uint16)
                data_matched = xr.DataArray(data_matched_arr,
                                            dims=data_channel.dims,
                                            coords=data_channel.coords,
                                            name=data_channel.name,
                                            attrs=data_channel.attrs)
                results_rnd.append(data_matched)
        results.append(xr.concat(results_rnd, dim='channel'))
    return xr.concat(results, dim='round')
