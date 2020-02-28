"""Tests for the terastitch.py module."""
import os
import shutil
import pytest

import dask

from . import terastitch


@pytest.fixture(name='test_dir')
def test_dir_fixture():
    testdir = '/media/ssd/starmap_terastitch_test'
    shutil.rmtree(os.path.join(testdir, 'processed'), ignore_errors=True)
    return testdir


def test_local(test_dir):
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    round_dct = {0: '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'}
    stitch_channels_dct = {0: 0}
    tiff_shape = (256, 2048, 2048)
    num_threads_stitch = 4

    result = terastitch.process_dataset(test_dir,
                                        dataset,
                                        round_dct,
                                        stitch_channels_dct,
                                        tiff_shape,
                                        num_threads_stitch,
                                        debug=False,
                                        force_remote=False)
    actual, = dask.compute(result)
    expected = [(0, os.path.join(test_dir, 'processed', dataset, 'stitched_tiff', 'R0'))]
    assert actual == expected


def test_remote(test_dir):
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    round_dct = {0: '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'}
    stitch_channels_dct = {0: 0}
    tiff_shape = (256, 2048, 2048)
    num_threads_stitch = 4

    result = terastitch.process_dataset(test_dir,
                                        dataset,
                                        round_dct,
                                        stitch_channels_dct,
                                        tiff_shape,
                                        num_threads_stitch,
                                        debug=True,
                                        force_remote=True)
    actual, = dask.compute(result)
    expected = [(0, os.path.join(test_dir, 'processed', dataset, 'stitched_tiff', 'R0'))]
    assert actual == expected
