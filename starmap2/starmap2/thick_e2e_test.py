"""End-to-end tests of thick section pipeline components."""
import dask.array as da
import numpy as np
import pandas as pd
from trackpy import artificial
import xarray as xr

from starmap2 import analysis
from starmap2 import detection
from starmap2 import registration_lib
from starmap2 import segmentation


def test_register_to_analyze(random):  # pylint: disable=unused-argument
    """Test registration through analysis on a simple dataset."""
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data01 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    data10 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data11 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    def make_arr(d_list, rnd):
        data = da.from_array(np.stack(d_list))
        dims = ['channel', 'z', 'y', 'x']
        arr = xr.DataArray(data, dims=dims, coords={'encoding': ('channel', ['DAPI', 'other'])})
        arr = arr.expand_dims({'round': [rnd]})
        return arr.stack(volume=('round', 'channel')).transpose('volume', ...)

    data = xr.concat([make_arr([data00, data01], 0), make_arr([data10, data11], 1)], dim='volume')

    round_base = 0
    stain_base = 'DAPI'
    dapi_channels = {0: 0, 1: 0}
    depth_xy = 0

    filter_size = 1
    gaussian_sigma = None
    clip_sigma = (4, 4)
    hysteresis_sigma = (1, 4)
    fill_volume = 6 * 6 * 6
    depth = (2, 5, 5)

    maxima_method = 'region_max'
    nuclei_footprint = np.ones((4, 4, 4))
    connectivity = 4

    cell_body_footprint = np.ones((4, 4, 4))
    iterations = 1

    data_dapi = data.sel(round=round_base, channel=dapi_channels[round_base])

    data_detect = detection.detect(data_dapi, filter_size, gaussian_sigma, clip_sigma, hysteresis_sigma, fill_volume,
                                   depth)
    # TODO: Remove need for data_dapi.data
    mask_nucleus = segmentation.segment(data_dapi.data, data_detect, maxima_method, nuclei_footprint, connectivity)
    mask_cell_body = segmentation.constant_dilation(mask_nucleus, cell_body_footprint, iterations)

    data_reg, _, _ = registration_lib.register(data, round_base, stain_base, depth_xy)
    df_nucleus, df_cell_body, df_nucleus_loc, df_cell_body_loc = analysis.analyze(data_reg, mask_nucleus,
                                                                                  mask_cell_body)

    check_df(df_nucleus, [1, 1, 1, 1], {
        'round': [0, 0, 1, 1],
        'channel': [0, 1, 0, 1],
        'sum': [334063.0, 1363129.0, 334063.0, 1363129.0],
    })
    check_df(df_cell_body, [1, 1, 1, 1], {
        'round': [0, 0, 1, 1],
        'channel': [0, 1, 0, 1],
        'sum': [0.0, 148080.0, 0.0, 148080.0],
    })
    check_df(df_nucleus_loc, [1], {'count': [1413], 'sum': [1413.], 'com_0': [25.], 'com_1': [25.], 'com_2': [25.]})
    check_df(df_cell_body_loc, [1], {'count': [1683]})


def check_df(df_actual, index, data):
    df_expected = pd.DataFrame(data, index=pd.Index(index, name='label'))
    pd.testing.assert_frame_equal(df_actual.compute(), df_expected, check_like=True)
