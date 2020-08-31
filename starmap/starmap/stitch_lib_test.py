"""Tests for the terastitch.py module."""
import logging
import pathlib
import shutil
import pytest

import dask
import numpy as np

from . import storage
from . import stitch_lib

DEBUG = False
CHUNKS = (128, 512, 512)


@pytest.mark.bigdata
def test_none_args_ignored(tmp_path):
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'
    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = str(testdata / round_name)
    processed_dir = str(tmp_path / 'processed')
    stains = ['stain%i' % s for s in range(2)]
    # Extra unneeded argument (layout) should be ignored.  This used to raise an assertion.
    stitch_lib.stitch_round(raw_prefix,
                            1,
                            stains,
                            processed_dir,
                            algorithm='single_fov',
                            chunks=CHUNKS,
                            fov=1,
                            layout=None)


@pytest.mark.bigdata
def test_single_fov(tmp_path):
    """Test "stitch" of a single_fov."""
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = str(testdata / round_name)
    processed_dir = str(tmp_path / 'processed')

    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(raw_prefix, 1, stains, processed_dir, algorithm='single_fov', chunks=CHUNKS, fov=1)
    dask.compute(task, scheduler='threads')

    actual = storage.read_array(processed_dir)
    assert actual.shape == (1, 2, 55, 2048, 2048)
    check_metadata(actual)


@pytest.mark.bigdata
def test_adjacent(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = str(testdata / round_name)
    processed_dir = str(tmp_path / 'processed')

    layout = np.array([[
        [0, 7],
        [1, 6],
    ]])
    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(raw_prefix,
                                   1,
                                   stains,
                                   processed_dir,
                                   algorithm='adjacent',
                                   chunks=CHUNKS,
                                   layout=layout)
    dask.compute(task, scheduler='threads')

    actual = storage.read_array(processed_dir)
    assert actual.shape == (1, 2, 55, 4096, 4096)
    check_metadata(actual)


@pytest.mark.bigdata
def test_adjacent_trim(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    raw_prefix = str(testdata / round_name)
    processed_dir = str(tmp_path / 'processed')

    layout = np.array([[
        [0, 7],
        [1, 6],
    ]])
    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(raw_prefix,
                                   1,
                                   stains,
                                   processed_dir,
                                   algorithm='adjacent',
                                   chunks=CHUNKS,
                                   layout=layout,
                                   trim=((10, 45), 2028, (10, 2000)))
    dask.compute(task, scheduler='threads')

    actual = storage.read_array(processed_dir)
    assert actual.shape == (1, 2, 35, 4056, 3980)
    check_metadata(actual)


TERASTITCH_TEST_CASES = [
    (False, 0, False, (1, 2, 55, 3973, 3964)),  # Single-channel stitching locally
    (False, 0, True, (1, 2, 55, 3973, 3964)),  # Single-channel stitching locally with GPU
    (True, 0, True, (1, 2, 55, 3973, 3964)),  # Single-channel stitching, force remote behavior (copies files)
    (False, 'max', True, (1, 2, 55, 3983, 3977)),  # Stitch based on max-project. Gives slightly different final size.
]


@pytest.mark.bigdata
@pytest.mark.gpu
@pytest.mark.slow
@pytest.mark.parametrize('force_remote,stitch_chn,use_gpu,expected_shape', TERASTITCH_TEST_CASES)
def test_terastitch(tmp_path, force_remote, stitch_chn, use_gpu, expected_shape):
    """Test terastitcher processing."""
    if DEBUG:
        logging.info('Debug is on and temporary directory is %s', tmp_path)
    round_name = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'

    testdata = pathlib.Path(__file__).parent.absolute() / 'testdata' / 'terastitch'
    dirname_raw = tmp_path / 'raw_data'
    shutil.copytree(testdata, dirname_raw)
    raw_prefix = dirname_raw / round_name
    processed_dir = str(tmp_path / 'processed')

    stains = ['stain%i' % s for s in range(2)]
    result = stitch_lib.stitch_round(str(raw_prefix),
                                     rnd=1,
                                     encoding=stains,
                                     processed_dir=processed_dir,
                                     algorithm='terastitch',
                                     chunks=CHUNKS,
                                     stitch_channel=stitch_chn,
                                     debug=DEBUG,
                                     force_remote=force_remote,
                                     worker_tmp=str(tmp_path),
                                     use_gpu=use_gpu)
    dask.compute(result, scheduler='threads')

    actual = storage.read_array(processed_dir)
    assert actual.shape == expected_shape
    check_metadata(actual)


def check_metadata(actual):
    assert actual.name == 'image'
    assert actual.dims == ('round', 'channel', 'z', 'y', 'x')
    assert actual.attrs['resolution'] == [1964, 301, 301]
    assert actual.attrs['processing'][0]['name'] == 'stitch'
    np.testing.assert_equal(actual.coords['round'].values, [1])
    np.testing.assert_equal(actual.coords['channel'].values, [0, 1])
