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
        mkdf(42, 0, 0, [[105], [10]]),
        mkdf(44, 0, 0, [[110], [5]]),
        mkdf(45, 0, 0, [[120], [15]]),
    ])
    df_dots_stats, df_carry_over, df_dots_largest = analysis_carry_over.analyze(df_joined,
                                                                                min_quantile=0,
                                                                                max_quantile=3,
                                                                                nquantiles=3,
                                                                                nlargest=1)
    assert df_dots_stats.shape == (1, 2)
    assert df_carry_over.shape == (1, 2)
    assert df_dots_largest.shape == (1, 1)


def mkdf(num, rnd_detect, chn_detect, signal):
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
    }).set_index('feature')
