"""Tests for dot_calling.py module."""
import pytest

import dask.dataframe as dd
from dask.dataframe.utils import assert_eq
import pandas as pd

from starmap import dot_calling


def create_coords(data, as_dask=False):
    columns = ['feature', 'z', 'y', 'x', 'mass', 'channel_detected', 'barcode', 'confidence', 'nbad', 'gene']
    frame = pd.DataFrame(data, columns=columns).set_index('feature')
    frame = frame.astype({'gene': pd.CategoricalDtype(categories=['geneA', 'geneB', 'geneC'])})
    return dd.from_pandas(frame, npartitions=2) if as_dask else frame


def create_signal(data, as_dask=False):
    """Helper method to create signal dataframes for testing."""
    columns = ['feature', 'round', 'channel', 'signal']
    frame = pd.DataFrame(data, columns=columns).set_index('feature')
    return dd.from_pandas(frame, npartitions=2) if as_dask else frame


@pytest.mark.smoke
@pytest.mark.parametrize('as_dask', [False, True])
def test_write_all_annotations(tmp_path, as_dask):
    data_coords = [
        [0, 1, 2, 3, 0.2, 0, '000000', [], 1, None],
        [1, 11, 12, 13, 1.2, 1, '001122', [], 2, 'geneA'],
        [2, 21, 22, 23, 2.2, 2, '112233', [], 3, 'geneB'],
        [3, 31, 32, 33, 3.2, 3, '223344', [], 4, 'geneB'],
        [4, 41, 42, 43, 4.2, 4, '334455', [], 1, None],
    ]
    df_coords = create_coords(data_coords, as_dask)
    genes = ['geneA', 'geneB', 'geneC']

    actual = dot_calling.write_all_annotations(df_coords,
                                               str(tmp_path),
                                               genes,
                                               resolution=[1, 1, 1],
                                               shape=(100, 100, 100))
    expected = pd.Series([str(tmp_path / 'geneA'), str(tmp_path / 'geneB')],
                         index=pd.CategoricalIndex(['geneA', 'geneB'], categories=genes, dtype='category', name='gene'))
    assert_eq(actual, expected)

    for gene in ['geneA', 'geneB']:
        assert (tmp_path / gene / 'info').exists()
        assert (tmp_path / gene / 'spatial0' / '0_0_0').exists()
