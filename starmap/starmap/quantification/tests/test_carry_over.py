"""Tests for analysize_carry_over.py module."""

import numpy as np
import pandas as pd
import pytest
from dask.array.utils import assert_eq

from starmap import quantification
from starmap.quantification import carry_over


@pytest.mark.smoke
def test_calculate_carry_over_correction():
    """Basic test that analysis works."""
    index = pd.Index([42, 44, 45, 92], name="feature")
    df_coords = pd.DataFrame({"round_detected": 0, "channel_detected": 0}, index=index)

    df_signal = pd.DataFrame(
        {
            "round": np.array([0, 1, 0, 1, 0, 1, 0, 1], np.int8),
            "channel": np.int8(0),
            "signal": np.array([105, 10, 110, 5, 120, 15, 150, 10]),
        },
        index=pd.Index([42, 42, 44, 44, 45, 45, 92, 92], name="feature"),
    )

    df_segment_join = pd.DataFrame(
        {"segment_id": 100}, index=pd.Index([92], name="feature")
    )

    df_full = quantification.prefilter(df_coords, df_signal, df_segment_join)

    df_dots, df_stats, df_stats_chan = quantification.calculate_carry_over_correction(
        df_full,
        min_quantile=0,
        max_quantile=1,
    )

    index = pd.Index([42, 42, 44, 44, 45, 45], name="feature")
    data = {
        "round_detected": 0,
        "channel_detected": 0,
        "round": np.array([0, 1, 0, 1, 0, 1], np.int8),
        "channel": np.int8(0),
        "signal": [105, 10, 110, 5, 120, 15],
        "signal_norm": [1, 0.095238, 1, 0.045455, 1, 0.125],
        "quantile": [0.3333333, 0.3333333, 0.6666666, 0.6666666, 1.0, 1.0],
    }
    dots_expected = pd.DataFrame(data, index=index)
    pd.testing.assert_frame_equal(df_dots, dots_expected, atol=0.000001)

    index = pd.MultiIndex.from_tuples(
        [(0, 0, 1, 0)], names=["round_detected", "channel_detected", "round", "channel"]
    )
    stats_expected = pd.DataFrame(
        {"num": 3, "median": 0.095238, "mad": 0.044125}, index=index
    )
    pd.testing.assert_frame_equal(df_stats, stats_expected, atol=0.000001)

    index = pd.MultiIndex.from_tuples(
        [(0, 0, 1)], names=["channel_detected", "channel", "round_delta"]
    )
    stats_chan_expected = pd.DataFrame(
        {"num": 3, "median": 0.095238, "mad": 0.044125}, index=index
    )
    pd.testing.assert_frame_equal(df_stats_chan, stats_chan_expected, atol=0.000001)


@pytest.mark.smoke
def test_calculate_carry_over_correction_empty():
    """Basic test that analysis works."""
    index = pd.Index([], dtype=np.int64, name="feature")
    df = pd.DataFrame(
        {
            "round_detected": np.array([], np.int8),
            "channel_detected": np.array([], np.int8),
            "round": np.array([], np.int8),
            "channel": np.array([], np.int8),
            "signal": np.array([], np.float32),
        },
        index=index,
    )

    _, df_stats, df_stats_chan = quantification.calculate_carry_over_correction(
        df, min_quantile=0, max_quantile=1
    )


@pytest.mark.smoke
def test_prefilter():
    """Basic test that prefilter works."""
    index = pd.Index([1, 3], name="feature")
    df_coords = pd.DataFrame(
        {"round_detected": [0, 1], "channel_detected": [1, 0]}, index=index
    )

    df_signal = pd.DataFrame(
        {
            "round": np.array([0, 0, 1, 1, 2, 2, 0, 0, 1, 1, 2, 2], np.int8),
            "channel": np.array([0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1], np.int8),
            "signal": np.array([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], np.float64),
        },
        index=pd.Index([1, 1, 1, 1, 1, 1, 3, 3, 3, 3, 3, 3], name="feature"),
    )

    df_segment_join = pd.DataFrame(
        {"segment_id": 92}, index=pd.Index([100], name="feature")
    )

    df_filtered = quantification.prefilter(df_coords, df_signal, df_segment_join)

    df_expected = pd.DataFrame(
        {
            "round_detected": [0, 0, 0, 1, 1, 1],
            "channel_detected": [1, 1, 1, 0, 0, 0],
            "round": np.array([0, 1, 2, 0, 1, 2], np.int8),
            "channel": np.array([1, 1, 1, 0, 0, 0], np.int8),
            "signal": np.array([1, 3, 5, 6, 8, 10], np.float64),
        },
        index=pd.Index([1, 1, 1, 3, 3, 3], name="feature"),
    )
    pd.testing.assert_frame_equal(df_filtered, df_expected)


@pytest.mark.smoke
def test_correction_matrix_delta1():
    """Tests that correction_matrix works for single round carry-over."""
    df_stats = create_stats(normalize=True)
    df_stats_chan = create_stats_chan(normalize=True)
    matrix_actual = carry_over.correction_matrix(
        df_stats, df_stats_chan, nrounds=4, nchannels=2, max_round_delta=1
    )
    matrix_expected = [
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.10, 1.00, 0.00, 0.00],
            [0.00, 0.00, 1.00, 0.00],  # Explicit zero -> no fallback at (0, 2, 2)
            [0.00, 0.00, 0.03, 1.00],
        ],
        [
            [1.00, 0.00, 0.00, 0.00],
            [0.08, 1.00, 0.00, 0.00],
            [0.00, 0.05, 1.00, 0.00],
            [0.00, 0.00, 0.02, 1.00],
        ],
    ]
    assert_eq(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_correction_matrix_delta2():
    """Tests that correction_matrix works for double round carry-over."""
    df_stats = create_stats(normalize=True)
    df_stats_chan = create_stats_chan(normalize=True)
    matrix_actual = carry_over.correction_matrix(
        df_stats, df_stats_chan, nrounds=4, nchannels=2, max_round_delta=2
    )
    matrix_expected = np.array(
        [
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
            ],
        ]
    )
    assert_eq(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_correction_matrix_min_frac():
    """Tests that correction_matrix works for double round carry-over."""
    df_stats = create_stats(normalize=True)
    df_stats_chan = create_stats_chan(normalize=True)
    matrix_actual = carry_over.correction_matrix(
        df_stats,
        df_stats_chan,
        nrounds=4,
        nchannels=2,
        max_round_delta=2,
        min_frac=0.04,
    )
    matrix_expected = np.array(
        [
            [
                [1.00, 0.00, 0.00, 0.00],
                [0.10, 1.00, 0.00, 0.00],
                [0.09, 0.00, 1.00, 0.00],
                [0.00, 0.06, 0.00, 1.00],
            ],
            [
                [1.00, 0.00, 0.00, 0.00],
                [0.08, 1.00, 0.00, 0.00],
                [0.07, 0.05, 1.00, 0.00],
                [0.00, 0.00, 0.00, 1.00],
            ],
        ]
    )
    assert_eq(matrix_actual, matrix_expected)


@pytest.mark.smoke
def test_apply_correction():
    """Basic test that solve handles metadata like names, attribtues, and coordinates correctly."""
    df_stats = create_stats()
    df_stats_chan = create_stats_chan()

    data = [
        ["cell", 42, 1, 2, 100.0],
        ["cell", 42, 2, 2, 10.0],
        ["cell", 42, 3, 2, 9.0],
        ["nucleus", 8, 1, 4, 100.0],
        ["nucleus", 8, 2, 4, 8.0],
        ["nucleus", 8, 3, 4, 7.0],
    ]
    df_signal = pd.DataFrame(
        data, columns=["kind", "segment", "round", "channel", "sum"]
    )
    df_signal = df_signal.set_index(["kind", "round", "channel", "segment"])
    df_signal = df_signal["sum"]

    # Not testing matrix here, since it is tested in other tests.
    _, df_corr = quantification.apply_carry_over_correction(
        df_signal, df_stats, df_stats_chan, max_delta=2, min_frac=0
    )

    expected = [
        ["cell", 42, 1, 2, 100.0],
        ["cell", 42, 2, 2, 0.0],
        ["cell", 42, 3, 2, 0.0],
        ["nucleus", 8, 1, 4, 100.0],
        ["nucleus", 8, 2, 4, 0.0],
        ["nucleus", 8, 3, 4, 0.0],
    ]
    df_expected = pd.DataFrame(
        expected, columns=["kind", "segment", "round", "channel", "sum_corrected"]
    )
    df_expected = df_expected.set_index(["kind", "round", "channel", "segment"])
    df_expected = df_expected["sum_corrected"]
    pd.testing.assert_series_equal(df_corr, df_expected)


def create_stats(normalize=False):
    stats_data = [
        [1, 2, 2, 2, 10, 0.10, 0.01],
        [1, 2, 3, 2, 10, 0.09, 0.01],
        [1, 4, 2, 4, 10, 0.08, 0.01],
        [1, 4, 3, 4, 10, 0.07, 0.01],
        [2, 2, 4, 2, 10, 0.06, 0.01],
        [2, 4, 3, 4, 10, 0.05, 0.01],
        [2, 2, 3, 2, 10, 0.00, 0.01],  # Explicit zero should not fall back
    ]
    df = pd.DataFrame(
        stats_data,
        columns=[
            "round_detected",
            "channel_detected",
            "round",
            "channel",
            "num",
            "median",
            "mad",
        ],
    )
    if normalize:
        carry_over.normalize(df, ["round", "round_detected"], [1, 2, 3, 4])
        carry_over.normalize(df, ["channel", "channel_detected"], [2, 4])
    return df


def create_stats_chan(normalize=False):
    stats_chan_data = [
        [2, 2, 1, 10, 0.03, 0.01],
        [4, 4, 1, 10, 0.02, 0.01],
        [4, 4, 2, 10, 0.01, 0.01],
    ]
    df = pd.DataFrame(
        stats_chan_data,
        columns=["channel_detected", "channel", "round_delta", "num", "median", "mad"],
    )
    if normalize:
        carry_over.normalize(df, ["channel", "channel_detected"], [2, 4])
    return df
