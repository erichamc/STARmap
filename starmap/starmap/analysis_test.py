"""Tests for analysis.py"""

import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from starmap import analysis


@pytest.fixture(autouse=True)
def dask_synchronous():
    with dask.config.set(scheduler='synchronous'):
        yield


@pytest.mark.smoke
def test_stats_image_zero():
    image = da.zeros(10, dtype=np.float, chunks=5)

    nucleus = np.zeros(10, dtype=np.int16)
    nucleus[1:3] = 1
    nucleus = da.asarray(nucleus, chunks=5)

    cell = np.zeros(10, dtype=np.int16)
    cell[0:4] = 1
    cell = da.asarray(cell, chunks=5)

    from scipy.ndimage import measurements
    nuc_objs = [slice(1, 3)], 3
    cell_objs = [slice(0, 4)], 3

    actual = analysis.stats(image, nucleus, cell, nuc_objs, cell_objs, desired_stats=['com', 'sum', 'count'],
                            bg_subtract=False).compute()

    data_expected = {'count': [2], 'sum': [0.], 'com_0': [np.nan]}
    index = pd.MultiIndex.from_tuples([(1, 'nucleus')], names=('label', 'kind'))
    expected = pd.DataFrame(data_expected, dtype=np.float, index=index)
    expected = expected.astype({'count': np.int64})
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


@pytest.mark.smoke
def test_stats_1d_kinds():
    image = np.zeros(40, dtype=np.float)
    image[8:12] += 5
    image[17:24] += 3
    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros((2, 40), dtype=np.int16)
    labels[0, 8:12] = 1
    labels[0, 17:24] = 2

    labels[1, 4:9] = 1

    labels = da.asarray(labels, chunks=20)

    actual = analysis.stats(image,
                            labels,
                            kinds=['mask1', 'mask2'],
                            desired_stats=['com', 'sum', 'count'],
                            bg_subtract=False).compute()

    data_expected = {
        'count': [4, 7, 5],
        'sum': [20., 21., 5.],
        'com_0': [9.5, 20., 8.],
    }

    index = pd.MultiIndex.from_tuples([(1, 'mask1'), (2, 'mask1'), (1, 'mask2')], names=('label', 'kind'))
    expected = pd.DataFrame(data_expected, index=index)

    pd.testing.assert_frame_equal(actual, expected, check_like=True, atol=0.1)


@pytest.mark.smoke
def test_stats_1d_levels():
    image = np.zeros(40, dtype=np.float)

    image[8:12] += 5
    image[9:11] += 1

    image[17:24] += 3
    image[19:21] += 1

    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros((1, 40), dtype=np.int16)
    labels[0, 8:12] = 1
    labels[0, 17:23] = 2
    labels = da.asarray(labels, chunks=20)

    levels = [2, 4, 6]

    actual = analysis.stats(image,
                            labels,
                            kinds=['mask'],
                            desired_stats=['com', 'sum', 'count'],
                            bg_subtract=False,
                            levels=levels).compute()

    data_expected = {
        'count': [4, 6],
        'sum': [22., 20.],
        'count_2': [4, 6],
        'sum_2': [14., 8.],
        'count_4': [4, 2],
        'sum_4': [6., 0.],
        'count_6': [2, 0],
        'sum_6': [0., 0.],
        'com_0': [9.5, 19.5],
    }
    index = pd.MultiIndex.from_tuples([(1, 'mask'), (2, 'mask')], names=('label', 'kind'))
    expected = pd.DataFrame(data_expected, index=index)

    pd.testing.assert_frame_equal(actual, expected, check_like=True, atol=0.1)


@pytest.mark.smoke
def test_stats_1d_sum_only():
    image = np.zeros(40, dtype=np.float)
    image[8:12] += 5
    image[17:24] += 3
    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros((1, 40), dtype=np.int16)
    labels[0, 8:12] = 1
    labels[0, 17:24] = 2
    labels = da.asarray(labels, chunks=20)

    actual = analysis.stats(image, labels, kinds=['mask'], desired_stats=['sum'], bg_subtract=False).compute()

    data_expected = {'sum': [20., 21.]}
    index = pd.MultiIndex.from_tuples([(1, 'mask'), (2, 'mask')], names=('label', 'kind'))
    expected = pd.DataFrame(data_expected, index=index)

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


@pytest.mark.smoke
def test_stats_2d():
    image = np.zeros((20, 20), dtype=np.float)
    image[12:14, 11:15] += 5
    image[8:12, 8:12] += 3
    image = da.asarray(image, chunks=10)

    labels = np.zeros((1, 20, 20), dtype=np.int16)
    labels[0, 12:14, 11:15] = 1
    labels[0, 8:12, 8:12] = 2
    labels = da.asarray(labels, chunks=10)

    actual = analysis.stats(image, labels, kinds=['mask'], desired_stats=['com', 'sum', 'count'],
                            bg_subtract=False).compute()

    data_expected = {
        'count': [8, 16],
        'sum': [40., 48.],
        'com_0': [12.5, 9.5],
        'com_1': [12.5, 9.5],
    }
    index = pd.MultiIndex.from_tuples([(1, 'mask'), (2, 'mask')], names=('label', 'kind'))
    expected = pd.DataFrame(data_expected, index=index)

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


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
    mask_nucleus[0, 0, 2:3] = 1
    mask_nucleus = xr.DataArray(da.asarray(mask_nucleus), dims=['round', 'channel', 'z'])

    mask_cell = np.zeros((1, 1, 12), dtype=np.int)
    mask_cell[0, 0, 1:4] = 1
    mask_cell = xr.DataArray(da.asarray(mask_cell), dims=['round', 'channel', 'z'])

    frame_signal, frame_stats = analysis.analyze(data, mask_nucleus, mask_cell)
    frame_signal, frame_stats = dask.compute(frame_signal, frame_stats)

    frame_signal = frame_signal.reset_index().set_index(['label', 'kind', 'round', 'channel'])

    def make_df(data, kind):
        tuples = [(1, kind, rnd, chn) for rnd in range(2) for chn in range(3)]
        index = pd.MultiIndex.from_tuples(tuples, names=('label', 'kind', 'round', 'channel'))
        data['encoding'] = ['stain0', 'stain1', 'stain2', 'stain3', 'stain4', 'stain5']
        return pd.DataFrame(data, index).astype({'sum': np.float32})

    frame_signal_expected = pd.concat([
        make_df({'sum': [4., 2., 1., 6., 3., 5.]}, 'nucleus'),
        make_df({'sum': [12., 7., 5., 13., 6., 10.]}, 'cell'),
        make_df({'sum': [8., 5., 4., 7., 3., 5.]}, 'cell_body'),
    ])
    pd.testing.assert_frame_equal(frame_signal, frame_signal_expected, check_like=True)

    def make_df2(data, kind):
        index = pd.MultiIndex.from_tuples([(1, kind)], names=('label', 'kind'))
        return pd.DataFrame(data, index).astype({'sum': np.float32, 'com_0': np.float32})

    frame_stats_expected = pd.concat([
        make_df2({
            'count': [1],
            'sum': [1.],
            'com_0': [2.]
        }, 'nucleus'),
        make_df2({
            'count': [3],
            'sum': [3.],
            'com_0': [2.]
        }, 'cell'),
        make_df2({
            'count': [2],
            'sum': [2.],
            'com_0': [2.]
        }, 'cell_body')
    ])
    pd.testing.assert_frame_equal(frame_stats, frame_stats_expected, check_like=True)


@pytest.mark.smoke
def test_analyze_different_chunking():
    """Verify that analysis can handle different chunkings."""
    data = xr.DataArray(da.zeros((2, 3, 12), chunks=12), dims=['round', 'channel', 'z'], coords=COORDS)

    mask_nucleus = xr.DataArray(da.zeros(12, dtype=np.int, chunks=3), dims=['z'])
    mask_cell_body = xr.DataArray(da.zeros(12, dtype=np.int, chunks=2), dims=['z'])

    # Used to throw an error when chunks were different
    analysis.analyze(data, mask_nucleus, mask_cell_body)


@pytest.mark.smoke
@pytest.mark.parametrize('shape', [(10, 10, 10), (100, 100, 100), (300, 512, 512)])
@pytest.mark.parametrize('label', [1, 2**60])
def test_stats_chunk_benchmark(benchmark, shape, label):
    half_shape = tuple(a // 2 for a in shape)
    image = np.ones(shape, dtype=np.uint16)
    labels = np.zeros(shape, dtype=np.uint64)
    labels[half_shape] = label

    actual = benchmark(analysis.stats_chunk, image, labels, 'mask', ['count', 'sum'], (0, 0, 0), 0)

    data_expected = {
        'label': np.array([label], np.uint64),
        'kind': ['mask'],
        'count': [1],
        'sum': [1.],
    }
    expected = pd.DataFrame(data_expected)
    pd.testing.assert_frame_equal(actual, expected, check_like=True)
