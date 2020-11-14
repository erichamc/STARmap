"""Tests for dot_calling.py module."""
import itertools
import pytest

import numpy as np
import pandas as pd

from starmap import dot_calling


def create_signal(data):
    """Helper method to create signal dataframes for testing."""
    columns = ['feature', 'round', 'channel', 'signal']
    return pd.DataFrame(data, columns=columns).set_index(['feature', 'round', 'channel'])


def create_expected(data):
    """Helper method to create expected dataframes for testing."""
    columns = ['feature', 'barcode', 'confidence', 'nbad', 'gene']
    return pd.DataFrame(data, columns=columns).set_index('feature')


def test_call_genes_by_max():
    """Simple test of 'max' algorithm."""
    data = [
        [42, 0, 0, 0.1],
        [42, 0, 1, 0.2],
        [42, 0, 2, 0.3],
        [42, 0, 3, 1.0],
        [42, 1, 0, 0.3],
        [42, 1, 1, 1.0],
        [42, 1, 2, 0.6],
        [42, 1, 3, 0.1],
        [42, 2, 0, 0.9],
        [42, 2, 1, 0.2],
        [42, 2, 2, 1.0],
        [42, 2, 3, 0.1],
    ]
    df_signal = create_signal(data)
    barcode_map = {'312': 'fakegene'}
    df_calls = dot_calling.call_genes(df_signal, barcode_map, algorithm='max', min_confidence_level=5)

    data_expected = {
        'feature': [42],
        'barcode': ['312'],
        'confidence': [[7.40, 4.47, 3.27]],
        'nbad': [2],
        'gene': ['fakegene'],
    }
    df_expected = create_expected(data_expected)
    pd.testing.assert_frame_equal(df_calls, df_expected, atol=0.01)


def test_call_genes_by_pct():
    """Simple test of 'pct' algorithm."""
    data = [
        [3, 0, 0, 0.2],
        [3, 0, 1, 0.1],
        [3, 0, 2, 0.4],
        [3, 0, 3, 0.8],
        [3, 1, 0, 0.2],
        [3, 1, 1, 1.0],
        [3, 1, 2, 0.7],
        [3, 1, 3, 0.4],
        [3, 2, 0, 0.3],
        [3, 2, 1, 0.4],
        [3, 2, 2, 1.0],
        [3, 2, 3, 0.1],
        [9, 0, 0, 0.2],
        [9, 0, 1, 1.0],
        [9, 0, 2, 0.3],
        [9, 0, 3, 0.2],
        [9, 1, 0, 1.0],
        [9, 1, 1, 0.7],
        [9, 1, 2, 0.9],
        [9, 1, 3, 0.2],
        [9, 2, 0, 0.3],
        [9, 2, 1, 0.4],
        [9, 2, 2, 0.9],
        [9, 2, 3, 1.0],
    ]
    df_signal = create_signal(data)
    barcode_map = {'212': 'geneA', '103': 'geneB'}
    df_calls = dot_calling.call_genes(df_signal, barcode_map, algorithm='pct', min_confidence_level=4)

    data_expected = {
        'feature': [9, 3],
        'barcode': ['103', '212'],
        'confidence': [[4.77, 3.01, 4.77], [3.01, 3.01, 4.77]],
        'nbad': [1, 2],
        'gene': ['geneB', 'geneA'],
    }
    df_expected = create_expected(data_expected)
    pd.testing.assert_frame_equal(df_calls, df_expected, atol=0.01, check_like=True)


def test_call_round():
    """Test underlying method for calling a channel for a single round."""
    data = [
        [0, 0, 0, 0.1],
        [0, 0, 1, 0.2],
        [0, 0, 2, 0.8],
        [0, 0, 3, 1.0],
        [0, 1, 0, 0.3],
        [0, 1, 1, 1.0],
        [0, 1, 2, 0.1],
        [0, 1, 3, 0.2],
        [0, 2, 0, 0.2],
        [0, 2, 1, 0.9],
        [0, 2, 2, 1.0],
        [0, 2, 3, 0.3],
    ]
    df_signal = create_signal(data)
    df_rounds = dot_calling.call_round(df_signal, 'signal')

    df_expected = pd.Series({'channel': 3., 'confidence': 3.80})
    pd.testing.assert_series_equal(df_rounds, df_expected, atol=0.1)


def test_sort_and_max_idx_4():
    """Check every permutation of fast sort."""
    for values_tuple in itertools.permutations([1, 2, 3, 4]):
        values = np.array(values_tuple)
        expected_max_idx = values.argmax()

        max_idx = dot_calling.sort_and_max_idx_4(values)

        assert max_idx == expected_max_idx, values_tuple
        np.testing.assert_equal(values, [4, 3, 2, 1], err_msg=str(values_tuple))


@pytest.mark.parametrize('nfeatures', [
    pytest.param(10, marks=pytest.mark.smoke),
    pytest.param(100, marks=pytest.mark.smoke),
    pytest.param(1000, marks=pytest.mark.slow),
    pytest.param(10000, marks=pytest.mark.slow),
])
@pytest.mark.parametrize('nrounds', [6, 10])
@pytest.mark.parametrize('nchannels', [4])
@pytest.mark.parametrize('algorithm', ['max'])
def test_call_genes_benchmark(benchmark, algorithm, nfeatures, nrounds, nchannels):
    """Benchmark feature calling different sized dataframes."""
    feature = np.repeat(np.arange(nfeatures), nrounds * nchannels)
    rnd = np.tile(np.repeat(np.arange(nrounds), nchannels), nfeatures)
    channel = np.tile(np.arange(nchannels), nrounds * nfeatures)
    signal = np.random.random_sample((nrounds * nchannels * nfeatures))

    df_signal = pd.DataFrame({'feature': feature, 'round': rnd, 'channel': channel, 'signal': signal})
    df_signal = df_signal.set_index(['feature', 'round', 'channel']).sort_index()

    benchmark(dot_calling.call_genes, df_signal, barcode_map={}, algorithm=algorithm)
