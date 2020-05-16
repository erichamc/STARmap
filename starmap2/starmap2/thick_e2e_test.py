"""End-to-end tests of thick section pipeline components."""
import dask.array as da
import numpy as np
from trackpy import artificial
import xarray as xr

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
        coords = ['channel', 'z', 'y', 'x']
        coords = [(c, range(s)) for c, s in zip(coords, data.shape)]
        arr = xr.DataArray(data, coords=coords)
        return arr.expand_dims({'round': [rnd]})

    data = {
        0: make_arr([data00, data01], 0),
        1: make_arr([data10, data11], 1),
    }

    round_base = 0
    dapi_channels = {0: 0, 1: 0}
    depth_xy = 0
    upsample_factor = 1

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

    data_dapi = data[round_base].sel(channel=dapi_channels[round_base]).squeeze('round')
    result = {}
    for rnd, data in data.items():
        if rnd == round_base:
            result[rnd] = {'registered': data}
        else:
            result[rnd] = registration_lib.register(data_dapi,
                                                    data,
                                                    dapi_channels,
                                                    depth_xy,
                                                    upsample_factor=upsample_factor)

    data_detect = detection.detect(data_dapi, filter_size, gaussian_sigma, clip_sigma, hysteresis_sigma, fill_volume,
                                   depth)

    data_nuclei = segmentation.segment(data_dapi, data_detect, maxima_method, nuclei_footprint, connectivity)

    data_cell_body = segmentation.constant_dilation(data_nuclei, cell_body_footprint, iterations)

    assert data_cell_body.shape == (50, 50, 50)
