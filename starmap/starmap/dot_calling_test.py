"""Tests for dot_calling.py module."""
import itertools
import pytest

import dask.dataframe as dd
from dask.dataframe.utils import assert_eq
import numpy as np
import pandas as pd

from starmap import dot_calling


def create_signal(data, as_dask=False):
    """Helper method to create signal dataframes for testing."""
    columns = ['feature', 'round', 'channel', 'signal']
    frame = pd.DataFrame(data, columns=columns).set_index('feature')
    return dd.from_pandas(frame, npartitions=2) if as_dask else frame


def create_expected(data):
    """Helper method to create expected dataframes for testing."""
    columns = ['feature', 'barcode', 'confidence', 'nbad', 'gene']
    return pd.DataFrame(data, columns=columns).set_index('feature')


@pytest.mark.smoke
@pytest.mark.parametrize('as_dask', [False, True])
def test_call_genes_by_max(as_dask):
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
    df_signal = create_signal(data, as_dask)
    barcode_map = {'312': 'fakegene'}
    df_calls = dot_calling.call_genes(df_signal, barcode_map, confidence_threshold=5)

    data_expected = {
        'feature': [42],
        'barcode': ['312'],
        'confidence': [[7.40, 4.47, 3.27]],
        'nbad': [2],
        'gene': ['fakegene'],
    }
    df_expected = create_expected(data_expected)
    assert_eq(df_calls, df_expected, atol=0.01)


@pytest.mark.smoke
@pytest.mark.parametrize('data, expected_channel, expected_confidence', [
    ([
        [0, 0, 0, 0.1],
        [0, 0, 1, 0.2],
        [0, 0, 2, 0.8],
        [0, 0, 3, 1.0],
    ], 3, 3.59),
    ([
        [0, 1, 0, 0.3],
        [0, 1, 1, 1.0],
        [0, 1, 2, 0.1],
        [0, 1, 3, 0.2],
    ], 1, 7.40),
    ([
        [0, 2, 0, 0.2],
        [0, 2, 1, 0.9],
        [0, 2, 2, 1.0],
        [0, 2, 3, 0.3],
    ], 2, 3.31),
])
def test_call_round(data, expected_channel, expected_confidence):
    """Test underlying method for calling a channel for a single round."""
    df_signal = create_signal(data)
    channel, confidence = dot_calling.call_round(df_signal)
    assert channel == expected_channel
    assert confidence == pytest.approx(expected_confidence, abs=0.01)


@pytest.mark.smoke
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
def test_call_genes_benchmark(benchmark, nfeatures, nrounds, nchannels):
    """Benchmark feature calling different sized dataframes."""
    feature = np.repeat(np.arange(nfeatures), nrounds * nchannels)
    rnd = np.tile(np.repeat(np.arange(nrounds), nchannels), nfeatures)
    channel = np.tile(np.arange(nchannels), nrounds * nfeatures)
    signal = np.random.random_sample((nrounds * nchannels * nfeatures))

    df_signal = pd.DataFrame({'feature': feature, 'round': rnd, 'channel': channel, 'signal': signal})
    df_signal = df_signal.set_index('feature')

    benchmark(dot_calling.call_genes, df_signal, barcode_map={}, confidence_threshold=5)
