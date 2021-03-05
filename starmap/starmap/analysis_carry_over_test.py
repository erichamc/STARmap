"""Tests for analysize_carry_over.py module."""

import pytest

import numpy as np
import pandas as pd
import xarray as xr

from starmap import analysis_carry_over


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

    index = pd.MultiIndex.from_tuples([(0, 0, 1)], names=['channel_detected', 'channel', 'round_delta'])
    stats_chan_expected = pd.DataFrame({'num': 4, 'median': 0.080952, 'mad': 0.036905}, index=index)
    pd.testing.assert_frame_equal(df_stats_chan, stats_chan_expected, atol=0.000001)


def create_stats():
    stats_data = [
        [1, 2, 2, 2, 10, 0.10, 0.01],
        [1, 2, 3, 2, 10, 0.09, 0.01],
        [1, 4, 2, 4, 10, 0.08, 0.01],
        [1, 4, 3, 4, 10, 0.07, 0.01],
        [2, 2, 4, 2, 10, 0.06, 0.01],
        [2, 4, 3, 4, 10, 0.05, 0.01],
        [2, 2, 3, 2, 10, 0.00, 0.01],  # Explicit zero should not fall back to stats_chan_data
    ]
    df_stats = pd.DataFrame(stats_data,
                            columns=['round_detected', 'channel_detected', 'round', 'channel', 'num', 'median', 'mad'])
    return df_stats.set_index(['round_detected', 'channel_detected', 'round', 'channel'])


def create_stats_chan():
    stats_chan_data = [
        [2, 2, 1, 10, 0.03, 0.01],
        [4, 4, 1, 10, 0.02, 0.01],
        [4, 4, 2, 10, 0.01, 0.01],
    ]
    df_stats_chan = pd.DataFrame(stats_chan_data,
                                 columns=['channel_detected', 'channel', 'round_delta', 'num', 'median', 'mad'])
    return df_stats_chan.set_index(['channel_detected', 'channel', 'round_delta'])


@pytest.mark.smoke
def test_correction_matrix_delta1():
    """Tests that correction_matrix works for single round carry-over."""
    df_stats = create_stats()
    df_stats_chan = create_stats_chan()
    rounds = [1,2,3,4]
    channels = [2, 4]
    matrix_actual = analysis_carry_over.correction_matrix(df_stats,
                                                          df_stats_chan,
                                                          rounds=rounds,
                                                          channels=channels,
                                                          max_round_delta=1)
    matrix_expected = np.array([
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.10, 1.00, 0.00, 0.00],
            [0.00, 0.00, 1.00, 0.00],  # Explicit zero leads to no fallback at (0, 2, 2)
            [0.00, 0.00, 0.03, 1.00],
        ],
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.08, 1.00, 0.00, 0.00],
            [0.00, 0.05, 1.00, 0.00],
            [0.00, 0.00, 0.02, 1.00],
        ]
    ])
    coords = [('channel', channels), ('round', rounds), ('round_detect', rounds)]
    matrix_expected = xr.DataArray(matrix_expected, coords=coords)
    xr.testing.assert_equal(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_correction_matrix_delta2():
    """Tests that correction_matrix works for double round carry-over."""
    df_stats = create_stats()
    df_stats_chan = create_stats_chan()
    rounds = [1,2,3,4]
    channels = [2, 4]
    matrix_actual = analysis_carry_over.correction_matrix(df_stats,
                                                          df_stats_chan,
                                                          rounds=rounds,
                                                          channels=channels,
                                                          max_round_delta=2)
    matrix_expected = np.array([
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.10, 1.00, 0.00, 0.00],
            [0.09, 0.00, 1.00, 0.00],
            [0.00, 0.06, 0.03, 1.00],
        ],
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.08, 1.00, 0.00, 0.00],
            [0.07, 0.05, 1.00, 0.00],
            [0.00, 0.01, 0.02, 1.00],
        ]
    ])
    coords = [('channel', channels), ('round', rounds), ('round_detect', rounds)]
    matrix_expected = xr.DataArray(matrix_expected, coords=coords)
    xr.testing.assert_equal(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_correction_matrix_min_frac():
    """Tests that correction_matrix works for double round carry-over."""
    df_stats = create_stats()
    df_stats_chan = create_stats_chan()
    rounds = [1, 2, 3, 4]
    channels = [2, 4]
    matrix_actual = analysis_carry_over.correction_matrix(df_stats,
                                                          df_stats_chan,
                                                          rounds=rounds,
                                                          channels=channels,
                                                          max_round_delta=2,
                                                          min_frac=0.04)
    matrix_expected = np.array([[
        [1.00, 0.00, 0.00, 0.00],
        [0.10, 1.00, 0.00, 0.00],
        [0.09, 0.00, 1.00, 0.00],
        [0.00, 0.06, 0.00, 1.00],
    ], [
        [1.00, 0.00, 0.00, 0.00],
        [0.08, 1.00, 0.00, 0.00],
        [0.07, 0.05, 1.00, 0.00],
        [0.00, 0.00, 0.00, 1.00],
    ]])
    coords = [('channel', channels), ('round', rounds), ('round_detect', rounds)]
    matrix_expected = xr.DataArray(matrix_expected, coords=coords)
    xr.testing.assert_equal(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_solve():
    """Basic test that solve handles metadata like names, attribtues, and coordinates correctly."""
    channels = [2, 5]
    rounds = [1, 2, 3]
    labels = [60, 10, 40, 100]

    matrix = [[
        [1.00, 0.00, 0.00],
        [0.10, 1.00, 0.00],
        [0.01, 0.09, 1.00],
    ], [
        [1.00, 0.00, 0.00],
        [0.08, 1.00, 0.00],
        [0.02, 0.07, 1.00],
    ]]
    matrix = xr.DataArray(matrix,
                          coords=[('channel', channels), ('round', rounds), ('round_detect', rounds)],
                          name='mixing_matrix',
                          attrs={'matrix': 'bar'})

    observed = [[[8., 0., 0., 2.], [0.8, 3., 0., 0.2], [0.08, 0.27, 1., 0.02]],
                [[0., 2., 0., 0.], [1., 0.16, 0., 1.], [0.07, 0.04, 3., 0.07]]]
    observed = xr.DataArray(observed,
                            coords=[('channel', channels), ('round', rounds), ('label', labels)],
                            name='data',
                            attrs={'test_key': 'test_val'})

    actual = analysis_carry_over.solve(observed, matrix)

    expected = [
        [[8., 0., 0., 2.],
        [0., 3., 0., 0.],
        [0., 0., 1., 0.]],
       [[0., 2., 0., 0.],
        [1., 0., 0., 1.],
        [0., 0., 3., 0.]]
    ]
    expected = xr.DataArray(expected,
                            coords=[('channel', channels), ('round', rounds), ('label', labels)],
                            name='data',
                            attrs={'test_key': 'test_val'})

    xr.testing.assert_identical(actual, expected)


@pytest.mark.smoke
def test_apply_correction():
    """Basic test that solve handles metadata like names, attribtues, and coordinates correctly."""
    df_stats = create_stats()
    df_stats_chan = create_stats_chan()

    data = [
        [42, 1, 2, 100.],
        [42, 2, 2, 10.],
        [42, 3, 2, 9.],
    ]
    df_signal = pd.DataFrame(data, columns=['label', 'round', 'channel', 'sum']).set_index('label')

    actual_matrix, actual_signal = analysis_carry_over.apply_correction(df_signal,
                                                                        df_stats,
                                                                        df_stats_chan,
                                                                        max_delta=2,
                                                                        min_frac=0)

    expected_matrix = [[[1., 0., 0.], [0.1, 1., 0.], [0.09, 0., 1.]]]
    expected_matrix = xr.DataArray(expected_matrix,
                                   coords=[('channel', [2]), ('round', [1, 2, 3]), ('round_detect', [1, 2, 3])])
    xr.testing.assert_allclose(actual_matrix, expected_matrix)

    expected_signal = xr.DataArray(0., coords=[('channel', [2]), ('round', [1, 2, 3]), ('label', [42])])
    expected_signal.loc[(2, 1, 42)] = 100
    xr.testing.assert_allclose(actual_signal, expected_signal)
