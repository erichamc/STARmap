"""Tests for the terastitch.py module."""
import pathlib
import pytest

import dask
import numpy as np

from starmap import io
from starmap import raw_data
from starmap import stitch_lib
from starmap import storage

DEBUG = True
CHUNKS = (128, 512, 512)
TESTDATA = str(pathlib.Path(__file__).parent.absolute() / 'testdata.big' / 'stitch_lib_test')
METADATA = raw_data.ImsMetadata(resolution=(1964, 301, 301),
                                shape=(55, 2048, 2048),
                                num_channels=2,
                                dtype='<u2',
                                fov_len=2)


@pytest.mark.bigdata
def test_none_args_ignored(tmp_path):
    processed_dir = str(tmp_path / 'processed')
    stains = ['stain%i' % s for s in range(2)]
    # Extra unneeded argument (layout) should be ignored.  This used to raise an assertion.
    stitch_lib.stitch_round(TESTDATA,
                            METADATA,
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
    processed_dir = str(tmp_path / 'processed')

    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(TESTDATA,
                                   METADATA,
                                   1,
                                   stains,
                                   processed_dir,
                                   algorithm='single_fov',
                                   chunks=CHUNKS,
                                   fov=1)
    dask.compute(task, scheduler='threads')

    actual = storage.read_array(processed_dir)
    assert actual.shape == (1, 2, 55, 2048, 2048)
    check_metadata(actual)


@pytest.mark.bigdata
def test_adjacent(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    processed_dir = str(tmp_path / 'processed')

    layout = np.array([[
        [0, 7],
        [1, 6],
    ]])
    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(TESTDATA,
                                   METADATA,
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
    processed_dir = str(tmp_path / 'processed')

    layout = np.array([[
        [0, 7],
        [1, 6],
    ]])
    stains = ['stain%i' % s for s in range(2)]
    task = stitch_lib.stitch_round(TESTDATA,
                                   METADATA,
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
]


@pytest.mark.bigdata
@pytest.mark.gpu
@pytest.mark.slow
@pytest.mark.parametrize('force_remote,stitch_chn,use_gpu,expected_shape', TERASTITCH_TEST_CASES)
def test_terastitch(tmp_path, force_remote, stitch_chn, use_gpu, expected_shape):
    """Test terastitcher processing."""
    processed_path = str(tmp_path / 'processed')
    solutions_path = str(tmp_path / 'solutions')
    stains = ['stain%i' % s for s in range(2)]
    result = stitch_lib.stitch_round(TESTDATA,
                                     METADATA,
                                     rnd=1,
                                     encoding=stains,
                                     processed_path=processed_path,
                                     solutions_path=solutions_path,
                                     algorithm='terastitch',
                                     chunks=CHUNKS,
                                     stitch_channel=stitch_chn,
                                     stitch_params=['--sH=50', '--sV=50', '--sD=1'],
                                     debug=DEBUG,
                                     force_remote=force_remote,
                                     worker_tmp=str(tmp_path),
                                     use_gpu=use_gpu)
    dask.compute(result, scheduler='threads')

    xml_files = io.listdir(solutions_path)
    expected_xml_files = {
        'CH_0_displproj.xml', 'CH_0_import.xml', 'CH_0_placetiles.xml', 'CH_0_displthres.xml', 'CH_0_displcompute.xml',
        'CH_0.xml', 'CH_1.xml', 'CH_1_import.xml', 'xml_import.xml'
    }
    assert set(xml_files) == expected_xml_files

    actual = storage.read_array(processed_path)
    assert actual.shape == expected_shape
    check_metadata(actual)


def check_metadata(actual):
    assert actual.name == 'image'
    assert actual.dims == ('round', 'channel', 'z', 'y', 'x')
    # Depending on which FOV is accessed for the round, there is a tiny difference in the calculated
    # resolution.
    assert (actual.attrs['resolution'] == [1964, 301, 301]) or (actual.attrs['resolution'] == [1964, 302, 302])
    assert actual.attrs['processing'][0]['name'] == 'stitch'
    np.testing.assert_equal(actual.coords['round'].values, [1])
    np.testing.assert_equal(actual.coords['channel'].values, [0, 1])
