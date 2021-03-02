"""Tests for analysize_carry_over.py module."""

import pathlib
import pytest

import numpy as np
import pandas as pd

from starmap import analysis_carry_over

TESTDATA = pathlib.Path(__file__).parent / 'testdata'


@pytest.mark.smoke
def test_analyze():
    """Basic test that analyze works."""
    index = pd.Index([42, 44, 45, 92], name='feature')
    df_coords = pd.DataFrame({'round_detected': 0, 'channel_detected': 0}, index=index)

    data = {'signal': [105, 10, 110, 5, 120, 15, 150, 10], 'round': [0, 1, 0, 1, 0, 1, 0, 1], 'channel': 0}
    index = pd.Index([42, 42, 44, 44, 45, 45, 92, 92], name='feature')
    df_signal = pd.DataFrame(data, index=index)

    df_segment_join = pd.DataFrame({'segment_id': 92}, index=pd.Index([100], name='feature'))

    df_dots, df_stats, df_stats_chan = analysis_carry_over.analyze(df_coords,
                                                                   df_signal,
                                                                   df_segment_join,
                                                                   rounds=[0, 1],
                                                                   channels=[0],
                                                                   min_quantile=0,
                                                                   max_quantile=1)

    index = pd.Index([42, 42, 44, 44, 45, 45, 92, 92], name='feature')
    data = {
        'round_detected': 0,
        'channel_detected': 0,
        'segment_id': pd.NA,
        'signal': [105, 10, 110, 5, 120, 15, 150, 10],
        'round': [0, 1, 0, 1, 0, 1, 0, 1],
        'channel': 0,
        'signal_detected': [105, 105, 110, 110, 120, 120, 150, 150],
        'signal_norm': [1, 0.095238, 1, 0.045455, 1, 0.125, 1, 0.066667],
        'quantile': [0.25, 0.25, 0.5, 0.5, 0.75, 0.75, 1, 1],
    }
    dots_expected = pd.DataFrame(data, index=index).astype({'segment_id': 'Int64'})
    pd.testing.assert_frame_equal(df_dots, dots_expected, atol=0.000001)

    index = pd.MultiIndex.from_tuples([(0, 0, 1, 0)], names=['round_detected', 'channel_detected', 'round', 'channel'])
    stats_expected = pd.DataFrame({'num': 4, 'median': 0.080952, 'mad': 0.036905}, index=index)
    pd.testing.assert_frame_equal(df_stats, stats_expected, atol=0.000001)

    index = pd.MultiIndex.from_tuples([(0, 0)], names=['channel_detected', 'channel'])
    stats_chan_expected = pd.DataFrame({'num': 4, 'median': 0.080952, 'mad': 0.036905}, index=index)
    pd.testing.assert_frame_equal(df_stats_chan, stats_chan_expected, atol=0.000001)
