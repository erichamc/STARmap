"""Tests for registration.py"""
import os

import dask.array as da
import numpy as np
import pandas as pd
import pytest
from trackpy.artificial import draw_spots
import xarray as xr

from . import featurization

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(name='img')
def img_fixture():  # pylint: disable=unused-argument
    """Fixture to create rounds of a dataset containing barcoded dots."""
    shape = (50, 50, 50)
    pos = np.array([[5, 14, 28], [8, 24, 11], [8, 26, 29], [44, 41, 29]])

    # Different dots appear in different rounds/channels.
    # Name implies imgRC, where R=round and C=channel
    img00 = draw_spots(shape, pos[np.array([0, 1])], size=2, noise_level=3, bitdepth=16)
    img01 = draw_spots(shape, pos[np.array([2, 3])], size=3, noise_level=3, bitdepth=16)
    img10 = draw_spots(shape, pos[np.array([0, 2])], size=4, noise_level=3, bitdepth=16)
    img11 = draw_spots(shape, pos[np.array([1, 3])], size=5, noise_level=3, bitdepth=16)

    img0 = np.stack([img00, img01])  # Round 0
    img1 = np.stack([img10, img11])  # Round 1
    return np.stack([img0, img1]) + 100


def test_extract_features(img):
    """Test to verify parallization works."""
    img = da.from_array(img).rechunk({3: 25, 4: 25})
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'])
    df_actual = featurization.extract_features(arr,
                                               featurize_round_base=0,
                                               featurize_depth=(0, 5, 5),
                                               featurize_minmass=100,
                                               featurize_diameter=(3, 5, 5),
                                               featurize_separation=(2, 4, 4),
                                               featurize_crop=(1, 3, 3))
    df_actual = df_actual[df_actual.mass > 50000]
    df_actual = df_actual.compute(scheduler='single-threaded')
    df_actual = df_actual.sort_values(['z', 'y', 'x']).reset_index(drop=True)
    df_actual.index.name = 'feature'

    fname = os.path.join(TESTDATA, 'extract_features.csv')

    # For recreating testdata
    # df_actual.to_csv(fname, float_format='%.2f')

    df_expected = pd.read_csv(fname, index_col='feature')
    pd.testing.assert_frame_equal(df_actual, df_expected, check_exact=False, check_less_precise=0)


def test_extract_features_block(img):
    """Test to verify basic functionality."""
    df_actual = featurization.extract_features_block(img,
                                                     rnd_base=0,
                                                     offsets=(0, 0, 0, 0, 0),
                                                     depth=(0, 0, 0, 0, 0),
                                                     minmass=None,
                                                     diameter=(3, 5, 5),
                                                     separation=(2, 4, 4),
                                                     crop=(1, 3, 3))
    df_actual = df_actual[df_actual.mass > 50000].sort_values(['z', 'y', 'x'])

    fname = os.path.join(TESTDATA, 'extract_features_block.csv')

    # For recreating testdata
    # df_actual.to_csv(fname, float_format='%.3f')

    df_expected = pd.read_csv(fname, index_col='feature')
    pd.testing.assert_frame_equal(df_actual, df_expected, check_exact=False, check_less_precise=0)
