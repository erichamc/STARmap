"""Tests for the terastitch.py module."""
import logging
import pathlib
import shutil
import pytest

import dask
import numpy as np
import xarray as xr

from . import storage
from . import stitch_lib

DEBUG = False


def test_single_fov(tmp_path):
    """Test "stitch" of a single_fov."""
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = testdata / round_name
    processed_dir = tmp_path / 'processed'

    task = stitch_lib.stitch_round(str(raw_prefix), 0, str(processed_dir), algorithm='single_fov', fov=1)
    dask.compute(task, scheduler='threads')

    actual = xr.open_zarr(str(processed_dir / 'stitch'))[storage.DATA_NAME]
    assert actual.shape == (2, 55, 2048, 2048)


def test_adjacent(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = testdata / round_name
    processed_dir = tmp_path / 'processed'

    layout = np.array([[
        [0, 7],
        [1, 6],
    ]])
    task = stitch_lib.stitch_round(str(raw_prefix), 0, str(processed_dir), algorithm='adjacent', layout=layout)
    dask.compute(task, scheduler='threads')

    actual = xr.open_zarr(str(processed_dir / 'stitch'))[storage.DATA_NAME]
    assert actual.shape == (2, 55, 4096, 4096)


TERASTITCH_TEST_CASES = [
    (False, 0, (2, 55, 3973, 3964)),  # Single-channel stitching locally
    (True, 0, (2, 55, 3973, 3964)),  # Single-channel stitching, force remote behavior (copy inputs in and outputs out)
    (False, 'max', (2, 55, 3983, 3977)),  # Stitch based on max-project. Gives slightly different final size.
]


# TODO: Remove this skip and give a custom mark that can be skipped based on command-line option instead.
@pytest.mark.skip(reason='Very slow test')
@pytest.mark.parametrize('force_remote,stitch_chn,expected_shape', TERASTITCH_TEST_CASES)
def test_terastitch(tmp_path, force_remote, stitch_chn, expected_shape):
    """Test terastitcher processing."""
    if DEBUG:
        logging.info('Debug is on and temporary directory is %s', tmp_path)
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    dirname_raw = tmp_path / 'raw_data'
    shutil.copytree(testdata, dirname_raw)
    raw_prefix = dirname_raw / round_name
    processed_dir = tmp_path / 'processed'

    result = stitch_lib.stitch_round(str(raw_prefix),
                                     rnd=0,
                                     processed_dir=str(processed_dir),
                                     algorithm='terastitch',
                                     stitch_channels_dct={'0': stitch_chn},
                                     debug=DEBUG,
                                     force_remote=force_remote,
                                     worker_tmp=str(tmp_path))
    dask.compute(result, scheduler='threads')

    actual = xr.open_zarr(str(processed_dir / 'stitch'))[storage.DATA_NAME]
    assert actual.shape == expected_shape
