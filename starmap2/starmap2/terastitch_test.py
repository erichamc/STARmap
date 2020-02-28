"""Tests for the terastitch.py module."""
import os
import shutil
from codecs import ignore_errors

import pytest

from . import terastitch

TEST_DATA_DIR = '/media/ssd/starmap_terastitch_test'


@pytest.fixture(name='rmdir')
def rmdir_fixture():
    shutil.rmtree(os.path.join(TEST_DATA_DIR, 'processed'), ignore_errors=True)


def test_stitch(rmdir):
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct_part'
    rnd = 0
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'
    stitch_channel = 0
    tiff_shape = (256, 2048, 2048)
    num_threads_stitch = 5
    stitcher = terastitch.LocalStitcher(TEST_DATA_DIR, dataset, tiff_shape, num_threads_stitch, debug=True)
    actual = stitcher.stitch(rnd, round_name, stitch_channel).compute()
    expected = os.path.join(TEST_DATA_DIR, 'processed', dataset, 'stitched_tiff', 'R0')
    assert actual == expected
