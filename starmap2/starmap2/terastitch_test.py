"""Tests for the terastitch.py module."""
import glob
import os
import pytest
import shutil

import dask
from skimage.io import imread

from . import terastitch

TEST_DIR = '/media/ssd/starmap_terastitch_test'


def setup_function():
    os.makedirs(os.path.join(TEST_DIR, 'processed'))


def teardown_function():
    shutil.rmtree(os.path.join(TEST_DIR, 'processed'))


@pytest.mark.parametrize('force_remote', [True, False])
def test_remote(force_remote):
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    round_dct = {0: '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'}
    stitch_channels_dct = {0: 0}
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
                                        debug=True,
                                        force_remote=force_remote)
    actual, = dask.compute(result)
    expected = [(0, result_dir)]
    assert actual == expected

    assert os.path.exists(result_dir)
    assert os.path.exists(os.path.join(result_dir, 'RES(3973x3964x55)'))
    expected_values = [102, 102, 103, 105]
    for chn in range(4):
        assert os.path.exists(os.path.join(result_dir, 'RES(3973x3964x55)', f'CH_{chn}'))
        file_list = glob.glob(os.path.join(result_dir, 'RES(3973x3964x55)', f'CH_{chn}', '*', '*', '*.tif'))
        assert len(file_list) == 4
        fname_tif = os.path.join(result_dir, 'RES(3973x3964x55)', f'CH_{chn}', '000000', '000000_000000',
                                 '000000_000000_000000.tif')
        result = imread(fname_tif)
        assert result.shape == (55, 2048, 2048)
        assert result[0, 0, 0] == expected_values[chn], 'Testing value of tif file %s' % fname_tif
