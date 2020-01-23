"""Tests for registration.py"""

import dask.array as da
from trackpy.artificial import draw_spots, gen_nonoverlapping_locations

from . import featurization


def test_extract_features():
    """Test to verify parallization works."""
    data = []
    for _ in range(2):  # Channels
        shape = (100, 100, 100)
        pos = gen_nonoverlapping_locations(shape, count=3, separation=5, margin=5)
        img = draw_spots(shape, pos, size=1, bitdepth=16)
        data.append(da.from_array(img))
    data = da.stack(data)

    df_actual = featurization.extract_features(data, xy_chunk=50, xy_depth=5)
    df_actual = df_actual.compute(scheduler='single-threaded')
    assert df_actual.shape == (6, 5)


def test_extract_features_block():
    """Test to verify basic functionality."""
    shape = (50, 50, 50)
    pos = gen_nonoverlapping_locations(shape, count=3, separation=5, margin=5)
    img = draw_spots(shape, pos, size=1, bitdepth=16)

    df_actual = featurization.extract_features_block(img, offsets=[0, 0, 0, 0])
    assert df_actual.shape == (3, 5)
