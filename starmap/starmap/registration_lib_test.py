"""Tests for registration.py"""
import pathlib
import pytest

import numpy as np
from scipy import ndimage
import xarray as xr
import tifffile
from trackpy import artificial

from starmap import registration_lib
from starmap import selection

TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big'


@pytest.fixture(name='raw_img')
def raw_img_fixture():
    """Produce a small 3d volume with a blob in each octant and at the center."""
    shape = (50, 50, 50)
    pos = [
        (12, 12, 12),
        (12, 12, 37),
        (12, 37, 12),
        (12, 37, 37),
        (37, 12, 12),
        (37, 12, 37),
        (37, 37, 12),
        (37, 37, 37),
        (25, 25, 25),
    ]
    return artificial.draw_spots(shape, pos, size=3, bitdepth=8)


@pytest.fixture(name='vol')
def vol_fixture(raw_img):
    """Test volume is of set of spheres, shifted slightly in each of 2 rounds x 2 channels."""
    data00 = raw_img  # stain0
    data01 = ndimage.shift(data00, (2, 1, -1))
    data02 = ndimage.shift(data00, (0, 1, 0))

    data10 = ndimage.shift(data00, (1, 0, 1))
    data11 = ndimage.shift(data00, (0, -1, 1))  # stain0
    data12 = ndimage.shift(data00, (1, 2, 1))

    data = np.stack([[data00, data01, data02], [data10, data11, data12]])
    coords = {
        'round': range(2),
        'channel': range(3),
        'encoding': (('round', 'channel'), [['stain0', 'stain1', 'stain4'], ['stain2', 'stain0', 'stain3']])
    }
    data = xr.DataArray(data, dims=['round', 'channel', 'z', 'y', 'x'], coords=coords)
    return data.chunk({'x': 25, 'y': 25})


@pytest.mark.smoke
def test_register(vol):
    round_base = 0
    stain_base = 'stain0'
    depth = (0, 3, 3)
    data_base = vol.sel(round=round_base)
    data_base = selection.sel_coord(data_base, 'encoding', stain_base).squeeze('channel')

    actual0, _, _ = registration_lib.register_round(vol[0], data_base, stain_base, depth)
    actual1, _, _ = registration_lib.register_round(vol[1], data_base, stain_base, depth)

    actual1 = actual1.fillna(0)

    expect0 = vol[0]
    expect1 = vol[1].shift(y=1, x=-1, fill_value=0)

    xr.testing.assert_allclose(actual0, expect0)
    xr.testing.assert_allclose(actual1, expect1)


# TODO: Create test for smoothing
# def test_register_smooth(vol):
#     round_base = 0
#     stain_base = 'stain0'
#     depth = (1, 3, 3)
#     result, _, _ = registration_lib.register(vol, round_base, stain_base, depth, smooth_factor=0)
#     actual = result.fillna(0)

#     data0 = vol.sel(round=0)
#     data1 = vol.sel(round=1).shift(y=1, x=-1, fill_value=0)
#     expected = xr.concat([data0, data1], dim='round')
#     xr.testing.assert_allclose(actual, expected, atol=1e-7)


@pytest.mark.smoke
@pytest.mark.bigdata
@pytest.mark.parametrize('upsample_factor,expected_shift', [
    (1, (-3, 22, -13)),
    (10, (-3.2, 22.4, -13.3)),
    (100, (-3.19, 22.42, -13.32)),
])
def test_calculate_shifts_chunk(benchmark, upsample_factor, expected_shift):
    chunk_base = tifffile.imread(TESTDATA_BIG / 'cells.tiff')
    chunk = tifffile.imread(TESTDATA_BIG / 'cells_shifted.tiff')  # shift = (3.19, -22.42, 13.32)

    actual = benchmark(registration_lib.calculate_shifts_chunk, chunk_base, chunk, upsample_factor)
    expected = np.array(expected_shift).reshape((1, 1, 1, 3))

    np.testing.assert_allclose(actual[..., :3], expected)  # shift
    np.testing.assert_allclose(actual[..., 3], 0.1, atol=0.1)  # error
    np.testing.assert_allclose(actual[..., 4], 0, atol=1e-3)  # diffphase


@pytest.mark.smoke
@pytest.mark.bigdata
@pytest.mark.parametrize('order', [1])
def test_apply_shift_chunk(benchmark, order):
    data = tifffile.imread(TESTDATA_BIG / 'cells.tiff')
    shift = (2.2, -1.1, 3.2)

    data_in = np.expand_dims(data, 0)  # Give it a channel dimension of size 1
    shift_in = np.array(shift).reshape((1, 1, 1, 1, 3))  # Expected to have size=1 z/y/x dimensions.
    actual = benchmark(registration_lib.apply_shift_chunk, data_in, shift_in, order=order)

    actual = np.squeeze(actual)
    expected = ndimage.shift(data, shift, order=order, mode='nearest')
    np.testing.assert_allclose(actual, expected, rtol=1e-7, atol=1e-7)
