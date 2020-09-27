"""Tests for analysis.py"""

import dask
import dask.array as da
import numpy as np
import pandas as pd
import xarray as xr

from starmap import analysis


def test_stats_labels_zero():
    image = da.arange(10, dtype=np.float, chunks=5)
    labels = da.zeros(10, dtype=np.int16, chunks=5)
    actual = analysis.stats(image, labels, desired_stats=['com', 'sum', 'count'], bg_subtract=False).compute()
    expected = pd.DataFrame(columns=['count', 'sum', 'com_0'], dtype=np.float, index=pd.Index([], name='label'))
    expected = expected.astype({'count': np.int64})
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_image_zero():
    image = da.zeros(10, dtype=np.float, chunks=5)

    labels = np.zeros(10, dtype=np.int16)
    labels[1:3] = 1
    labels = da.asarray(labels, chunks=5)

    actual = analysis.stats(image, labels, desired_stats=['com', 'sum', 'count'], bg_subtract=False).compute()

    data_expected = {'count': [2], 'sum': [0.], 'com_0': [np.nan]}
    expected = pd.DataFrame(data_expected, dtype=np.float, index=pd.Index([1], name='label'))
    expected = expected.astype({'count': np.int64})
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_1d():
    image = np.full(40, 100, dtype=np.float)
    image[8:12] += 5
    image[17:24] += 3
    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros(40, dtype=np.int16)
    labels[8:12] = 1
    labels[17:24] = 2
    labels = da.asarray(labels, chunks=20)

    actual = analysis.stats(image, labels, desired_stats=['com', 'sum', 'count'], bg_subtract=True).compute()

    data_expected = {'count': [4, 7], 'sum': [20., 21.], 'com_0': [9.5, 20.]}
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_1d_levels():
    image = np.full(40, 100, dtype=np.float)

    image[8:12] += 5
    image[9:11] += 1

    image[17:24] += 3
    image[19:21] += 1

    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros(40, dtype=np.int16)
    labels[8:12] = 1
    labels[17:23] = 2
    labels = da.asarray(labels, chunks=20)

    levels = [102, 104, 106]

    actual = analysis.stats(image, labels, desired_stats=['com', 'sum', 'count'], bg_subtract=True,
                            levels=levels).compute()

    data_expected = {
        'count': [4, 6],
        'sum': [22., 20.],
        'count_102': [4, 6],
        'sum_102': [22., 20.],
        'count_104': [4, 2],
        'sum_104': [22., 8.],
        'count_106': [2, 0],
        'sum_106': [12., 0.],
        'com_0': [9.5, 19.5],
    }
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True, atol=0.1)


def test_stats_1d_sum_only():
    image = np.full(40, 100, dtype=np.float)
    image[8:12] += 5
    image[17:24] += 3
    image = da.asarray(image, chunks=20)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros(40, dtype=np.int16)
    labels[8:12] = 1
    labels[17:24] = 2
    labels = da.asarray(labels, chunks=20)

    actual = analysis.stats(image, labels, desired_stats=['sum'], bg_subtract=True).compute()

    data_expected = {'sum': [20., 21.]}
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_2d():
    image = np.full((20, 20), 100, dtype=np.float)
    image[12:14, 11:15] += 5
    image[8:12, 8:12] += 3
    image = da.asarray(image, chunks=10)

    labels = np.zeros((20, 20), dtype=np.int16)
    labels[12:14, 11:15] = 1
    labels[8:12, 8:12] = 2
    labels = da.asarray(labels, chunks=10)

    actual = analysis.stats(image, labels, desired_stats=['com', 'sum', 'count'], bg_subtract=True).compute()

    data_expected = {
        'count': [8, 16],
        'sum': [40., 48.],
        'com_0': [12.5, 9.5],
        'com_1': [12.5, 9.5],
    }
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


COORDS = {
    'round': range(2),
    'channel': range(3),
    'encoding': (('round', 'channel'), [['stain0', 'stain1', 'stain2'], ['stain3', 'stain4', 'stain5']])
}


def test_analyze():
    image = np.zeros((2, 3, 12))
    image[0, 0, 1:4] = (3, 4, 5)
    image[0, 1, 1:4] = (2, 2, 3)
    image[0, 2, 1:4] = (2, 1, 2)
    image[1, 0, 1:4] = (5, 6, 2)
    image[1, 1, 1:4] = (2, 3, 1)
    image[1, 2, 1:4] = (4, 5, 1)
    image = da.asarray(image)

    mask_nucleus = np.zeros(12, dtype=np.int)
    mask_nucleus[2:3] = 1
    mask_nucleus = xr.DataArray(mask_nucleus, dims=['z'])

    mask_cell = np.zeros(12, dtype=np.int)
    mask_cell[1:4] = 1
    mask_cell = xr.DataArray(mask_cell, dims=['z'])

    data = xr.DataArray(image, dims=['round', 'channel', 'z'], coords=COORDS)

    results = analysis.analyze(data, mask_nucleus, mask_cell)
    df_nucleus, df_cell, df_cell_body, df_nucleus_loc, df_cell_loc, df_cell_body_loc = dask.compute(*results)

    data_nucleus_expected = {
        'round': [0, 0, 0, 1, 1, 1],
        'channel': [0, 1, 2, 0, 1, 2],
        'encoding': ['stain0', 'stain1', 'stain2', 'stain3', 'stain4', 'stain5'],
        'sum': [4., 2., 1., 6., 3., 5.],
    }
    df_nucleus_expected = pd.DataFrame(data_nucleus_expected, index=pd.Index([1, 1, 1, 1, 1, 1], name='label'))
    pd.testing.assert_frame_equal(df_nucleus, df_nucleus_expected, check_like=True)

    data_cell_expected = {
        'round': [0, 0, 0, 1, 1, 1],
        'channel': [0, 1, 2, 0, 1, 2],
        'encoding': ['stain0', 'stain1', 'stain2', 'stain3', 'stain4', 'stain5'],
        'sum': [12., 7., 5., 13., 6., 10.],
    }
    df_cell_expected = pd.DataFrame(data_cell_expected, index=pd.Index([1, 1, 1, 1, 1, 1], name='label'))
    pd.testing.assert_frame_equal(df_cell, df_cell_expected, check_like=True)

    data_cell_body_expected = {
        'round': [0, 0, 0, 1, 1, 1],
        'channel': [0, 1, 2, 0, 1, 2],
        'encoding': ['stain0', 'stain1', 'stain2', 'stain3', 'stain4', 'stain5'],
        'sum': [8., 5., 4., 7., 3., 5.],
    }
    df_cell_body_expected = pd.DataFrame(data_cell_body_expected, index=pd.Index([1, 1, 1, 1, 1, 1], name='label'))
    pd.testing.assert_frame_equal(df_cell_body, df_cell_body_expected, check_like=True)

    data_nucleus_loc_expected = {
        'count': [1],
        'sum': [1.],
        'com_0': [2.],
    }
    df_nucleus_loc_expected = pd.DataFrame(data_nucleus_loc_expected, index=pd.Index([1], name='label'))
    pd.testing.assert_frame_equal(df_nucleus_loc, df_nucleus_loc_expected, check_like=True)

    data_cell_loc_expected = {'count': [3], 'sum': [3.], 'com_0': [2.]}
    df_cell_loc_expected = pd.DataFrame(data_cell_loc_expected, index=pd.Index([1], name='label'))
    pd.testing.assert_frame_equal(df_cell_loc, df_cell_loc_expected, check_like=True)

    data_cell_body_loc_expected = {'count': [2], 'sum': [2.], 'com_0': [2.]}
    df_cell_body_loc_expected = pd.DataFrame(data_cell_body_loc_expected, index=pd.Index([1], name='label'))
    pd.testing.assert_frame_equal(df_cell_body_loc, df_cell_body_loc_expected, check_like=True)


def test_analyze_different_chunking():
    """Verify that analysis can handle different chunkings."""
    data = xr.DataArray(da.zeros((2, 3, 12), chunks=12), dims=['round', 'channel', 'z'], coords=COORDS)

    mask_nucleus = xr.DataArray(da.zeros(12, dtype=np.int, chunks=3), dims=['z'])
    mask_cell_body = xr.DataArray(da.zeros(12, dtype=np.int, chunks=2), dims=['z'])

    # Used to throw an error when chunks were different
    analysis.analyze(data, mask_nucleus, mask_cell_body)
