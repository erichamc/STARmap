"""Tests for the terastitch.py module."""
import os
import pathlib
import shutil
import pytest

import dask
import dask.array as da

from . import terastitch

DEBUG = False

TEST_STITCH_TEST_CASES = [
    (False, 0, (2, 55, 3973, 3964)),  # Single-channel stitching locally
    (True, 0, (2, 55, 3973, 3964)),  # Single-channel stitching, force remote behavior (copy inputs in and outputs out)
    (False, 'max', (2, 55, 3983, 3977)),  # Stitch based on max-project. Gives slightly different final size.
]


# TODO: Remove this skip and give a custom mark that can be skipped based on command-line option instead.
@pytest.mark.skip(reason='Very slow test')
@pytest.mark.parametrize('force_remote,stitch_chn,expected_shape', TEST_STITCH_TEST_CASES)
def test_process_dataset(tmp_path, force_remote, stitch_chn, expected_shape):
    """Test terastitcher processing."""
    dataset = 'degas_r1_dapi_stitchtest4x4w5pct'
    round_dct = {0: '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'}
    stitch_channels_dct = {0: stitch_chn}
    tiff_shape = (256, 2048, 2048)
    num_threads_stitch = 4

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    dirname_raw = tmp_path / 'raw' / dataset
    shutil.copytree(testdata, dirname_raw)

    result = terastitch.process_dataset(str(tmp_path),
                                        dataset,
                                        round_dct,
                                        stitch_channels_dct,
                                        tiff_shape,
                                        num_threads_stitch,
                                        debug=DEBUG,
                                        force_remote=force_remote,
                                        worker_tmp=tmp_path)
    dask.compute(result, scheduler='threads')

    result_dir = os.path.join(tmp_path, 'processed', dataset, 'stitched', 'R0', 'zarr')
    actual = da.from_zarr(result_dir)
    assert actual.shape == expected_shape
