"""Tests for the terastitch.py module."""
import glob
import os
import shutil

import pytest

import dask

from . import terastitch

TEST_DIR = '/media/ssd/starmap_terastitch_test'
DEBUG = False


def setup_function():
    shutil.rmtree(os.path.join(TEST_DIR, 'processed'), ignore_errors=True)
    os.makedirs(os.path.join(TEST_DIR, 'processed'))


def teardown_function():
    if not DEBUG:
        shutil.rmtree(os.path.join(TEST_DIR, 'processed'))


TEST_STITCH_TEST_CASES = [
    (False, 0, 'RES(3973x3964x55)'),  # Single-channel stitching locally
    (True, 0, 'RES(3973x3964x55)'),  # Single-channel stitching, force remote behavior (copy inputs in and outputs out)
    (False, 'max', 'RES(3974x3967x55)'),  # Stitch based on max-project. Gives slightly different final size.
]


@pytest.mark.parametrize('force_remote,stitch_chn,expected_resolution', TEST_STITCH_TEST_CASES)
def test_stitch(force_remote, stitch_chn, expected_resolution):
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    round_dct = {0: '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'}
    stitch_channels_dct = {0: stitch_chn}
    tiff_shape = (256, 2048, 2048)
    num_threads_stitch = 4

    result_dir = os.path.join(TEST_DIR, 'processed', dataset, 'stitched_tiff', 'R0')
    assert not os.path.exists(result_dir)  # Just make sure it does not already exist

    result = terastitch.process_dataset(TEST_DIR,
                                        dataset,
                                        round_dct,
                                        stitch_channels_dct,
                                        tiff_shape,
                                        num_threads_stitch,
                                        debug=DEBUG,
                                        force_remote=force_remote)
    actual, = dask.compute(result)
    expected = [(0, result_dir)]
    assert actual == expected

    assert os.path.exists(result_dir)
    assert os.path.exists(os.path.join(result_dir, expected_resolution))
    for chn in range(4):
        assert os.path.exists(os.path.join(result_dir, expected_resolution, f'CH_{chn}'))
        file_list = glob.glob(os.path.join(result_dir, expected_resolution, f'CH_{chn}', '*', '*', '*.tif'))
        assert len(file_list) == 4
