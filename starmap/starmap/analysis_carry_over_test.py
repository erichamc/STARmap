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
    df_joined = pd.concat([
        mkdf(42, 0, 0, [[105], [10]], None),
        mkdf(44, 0, 0, [[110], [5]], None),
        mkdf(45, 0, 0, [[120], [15]], None),
        mkdf(92, 0, 0, [[150], [10]], 100),
    ])
    df_dots_stats, df_carry_over, df_dots_largest = analysis_carry_over.analyze(df_joined,
                                                                                min_quantile=0,
                                                                                max_quantile=3,
                                                                                nquantiles=3,
                                                                                nlargest=1)

    index = pd.MultiIndex.from_tuples([(0, 0)], names=['round', 'channel'])
    df_dots_stats_expected = pd.DataFrame({'size': 3, 'median': 110}, index=index)
    pd.testing.assert_frame_equal(df_dots_stats, df_dots_stats_expected)

    index = pd.MultiIndex.from_tuples([(0, 0, 1)], names=['round_detected', 'channel_detected', 'round'])
    df_carry_over_expected = pd.DataFrame({'mean': 0.088564, 'std': 0.04019}, index=index)
    pd.testing.assert_frame_equal(df_carry_over, df_carry_over_expected, atol=0.000001)

    df_dots_largest_expected = pd.DataFrame({'feature': [45]}, index=pd.Index([45], name='feature'))
    pd.testing.assert_frame_equal(df_dots_largest, df_dots_largest_expected)


def mkdf(num, rnd_detect, chn_detect, signal, segment_id):
    """Helper function to create dataframes for dot signals."""
    signal = np.asarray(signal)
    nrnd, nchn = signal.shape

    rnds = np.repeat(range(nrnd), nchn)  # 0, 0, 0, 1, 1, 1, ...
    chns = np.tile(range(nchn), nrnd)  # 0, 1, 2, 0, 1, 2, ...

    return pd.DataFrame({
        'feature': num,
        'round_detected': rnd_detect,
        'channel_detected': chn_detect,
        'round': rnds,
        'channel': chns,
        'signal': signal.ravel(),
        'segment_id': segment_id,
    }).set_index('feature').astype({'segment_id': 'Int64'})
