"""Tests for analysis.py"""

import dask.array as da
import numpy as np
import pandas as pd
import xarray as xr

from starmap2 import analysis


def test_stats_labels_zero():
    image = da.arange(10, dtype=np.float, chunks=5)
    labels = da.zeros(10, dtype=np.int16, chunks=5)
    actual = analysis.stats(image, labels).compute()
    expected = pd.DataFrame(columns=['count', 'sum', 'com_0'], dtype=np.float, index=pd.Index([], name='label'))
    expected = expected.astype({'count': np.int64})
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_image_zero():
    image = da.zeros(10, dtype=np.float, chunks=5)

    labels = np.zeros(10, dtype=np.int16)
    labels[1:3] = 1
    labels = da.asarray(labels, chunks=5)

    actual = analysis.stats(image, labels).compute()

    data_expected = {'count': [2], 'sum': [0.], 'com_0': [np.nan]}
    expected = pd.DataFrame(data_expected, dtype=np.float, index=pd.Index([1], name='label'))
    expected = expected.astype({'count': np.int64})
    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_1d():
    image = da.arange(10, dtype=np.float, chunks=5)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros(10, dtype=np.int16)
    labels[1:3] = 1
    labels[4:8] = 2
    labels = da.asarray(labels, chunks=5)

    actual = analysis.stats(image, labels).compute()

    data_expected = {'count': [2, 4], 'sum': [3., 22.], 'com_0': [5 / 3, 126 / 22]}
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_1d_sum_only():
    image = da.arange(10, dtype=np.float, chunks=5)

    # Chunking on labels is such that label=2 is present in multiple chunks
    labels = np.zeros(10, dtype=np.int16)
    labels[1:3] = 1
    labels[4:8] = 2
    labels = da.asarray(labels, chunks=5)

    actual = analysis.stats(image, labels, desired_stats=['sum']).compute()

    data_expected = {'sum': [3., 22.]}
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_stats_2d():
    image = da.arange(64, dtype=np.float).reshape((8, 8)).rechunk(4)

    labels = np.zeros((8, 8), dtype=np.int16)
    labels[2] = 1
    labels[:, 5] = 2
    labels[3:6, :2] = 3
    labels = da.asarray(labels, chunks=4)

    actual = analysis.stats(image, labels).compute()

    data_expected = {
        'count': [7, 8, 6],
        'sum': [135., 264., 195.],
        'com_0': [2., 1260 / 264, 812 / 195],
        'com_1': [483 / 135, 5., 99 / 195],
    }
    expected = pd.DataFrame(data_expected, index=pd.Index([1, 2, 3], name='label'))

    pd.testing.assert_frame_equal(actual, expected, check_like=True)


def test_analyze_different_chunking():
    """Verify that analysis can handle different chunkings."""
    dims = ['round', 'channel', 'z']
    data = xr.DataArray(da.zeros((2, 3, 12), dtype=np.float, chunks=12), dims=dims).stack(volume=('round', 'channel'))
    mask_nucleus = xr.DataArray(da.zeros(12, dtype=np.int, chunks=3), dims=['z'])
    mask_cell_body = xr.DataArray(da.zeros(12, dtype=np.int, chunks=2), dims=['z'])

    # Used to throw an error when chunks were different
    analysis.analyze(data, mask_nucleus, mask_cell_body)
