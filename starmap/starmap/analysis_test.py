"""Tests for analysis.py"""

import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from starmap import analysis
from starmap import storage


@pytest.fixture(autouse=True)
def dask_synchronous():
    with dask.config.set(scheduler='synchronous'):
        yield


COORDS = {
    'round': range(2),
    'channel': range(3),
    'encoding': (('round', 'channel'), [['stain0', 'stain1', 'stain2'], ['stain3', 'stain4', 'stain5']])
}


@pytest.mark.smoke
def test_analyze():
    image = np.zeros((2, 3, 12))
    image[0, 0, 1:4] = (3, 4, 5)
    image[0, 1, 1:4] = (2, 2, 3)
    image[0, 2, 1:4] = (2, 1, 2)
    image[1, 0, 1:4] = (5, 6, 2)
    image[1, 1, 1:4] = (2, 3, 1)
    image[1, 2, 1:4] = (4, 5, 1)
    data = xr.DataArray(da.asarray(image), dims=['round', 'channel', 'z'], coords=COORDS)

    mask_nucleus = np.zeros((1, 1, 12), dtype=np.int)
    mask_nucleus[0, 0, 2:3] = 4
    mask_nucleus = xr.DataArray(da.asarray(mask_nucleus), dims=['round', 'channel', 'z'])

    mask_cell = np.zeros((1, 1, 12), dtype=np.int)
    mask_cell[0, 0, 1:4] = 8
    mask_cell = xr.DataArray(da.asarray(mask_cell), dims=['round', 'channel', 'z'])

    frame_signal, frame_stats = analysis.analyze(data, mask_nucleus, mask_cell)
    frame_signal, frame_stats = dask.compute(frame_signal, frame_stats)

    frame_signal = frame_signal.reset_index().set_index(['label', 'kind', 'round', 'channel'])

    def make_df(data, label, kind):
        tuples = [(label, kind, rnd, chn) for rnd in range(2) for chn in range(3)]
        index = pd.MultiIndex.from_tuples(tuples, names=('label', 'kind', 'round', 'channel'))
        data['encoding'] = ['stain0', 'stain1', 'stain2', 'stain3', 'stain4', 'stain5']
        return pd.DataFrame(data, index).astype({'sum': np.float32})

    frame_signal_expected = pd.concat([
        make_df({'sum': [4., 2., 1., 6., 3., 5.]}, 4, 'nucleus'),
        make_df({'sum': [12., 7., 5., 13., 6., 10.]}, 8, 'cell'),
        make_df({'sum': [8., 5., 4., 7., 3., 5.]}, 8, 'cell_body'),
    ])
    pd.testing.assert_frame_equal(frame_signal, frame_signal_expected, check_like=True)

    def make_df2(data, label, kind):
        index = pd.MultiIndex.from_tuples([(label, kind)], names=('label', 'kind'))
        return pd.DataFrame(data, index).astype({'count': np.int64, 'sum': np.float32, 'com_0': np.float32})

    frame_stats_expected = pd.concat([
        make_df2({
            'count': [1],
            'sum': [1.],
            'com_0': [2.]
        }, 4, 'nucleus'),
        make_df2({
            'count': [3],
            'sum': [3.],
            'com_0': [2.]
        }, 8, 'cell'),
        make_df2({
            'count': [2],
            'sum': [2.],
            'com_0': [2.]
        }, 8, 'cell_body')
    ])
    pd.testing.assert_frame_equal(frame_stats, frame_stats_expected, check_like=True)

@pytest.mark.slow
@pytest.mark.bigdata
def test_analyze_benchmark(benchmark, testdata_big):
    # Read data into memory.
    data_dir = testdata_big / 'analysis_benchmark' / 'data'
    data = storage.read_array(str(data_dir / 'data_reg'))
    nuc = storage.read_array(str(data_dir/ 'mask_nuc'))
    cell = storage.read_array(str(data_dir/ 'mask_cell'))
    data, nuc, cell = dask.compute(data, nuc, cell)

    # Setup dask graph
    df_signal, df_stats = analysis.analyze(data, nuc, cell)

    df_signal, df_stats = benchmark(dask.compute, df_signal, df_stats)

    expected_dir = testdata_big / 'analysis_benchmark' / 'expected'
    # df_signal.to_parquet(expected_dir / 'signal')
    # df_stats.to_parquet(expected_dir/ 'stats')
    df_signal_expected = pd.read_parquet(expected_dir / 'signal')
    df_stats_expected = pd.read_parquet(expected_dir / 'stats')

    pd.testing.assert_frame_equal(df_signal, df_signal_expected, check_like=True)
    pd.testing.assert_frame_equal(df_stats, df_stats_expected, check_like=True)
