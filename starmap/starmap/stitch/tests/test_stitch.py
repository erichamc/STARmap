"""Tests for the terastitch.py module."""
import pathlib

import dask
import pytest
import tifffile
from dask.array.utils import assert_eq

from starmap import stitch, storage
from starmap.utils import os_lib

DEBUG = False
LAYOUT = [[[0, 7], [1, 6]]]
TESTDIR = pathlib.Path(__file__).parent.absolute()
TESTDATA = TESTDIR / "testdata"
SHAPE = (5, 48, 48)
NUM_CHANNELS = 2
DTYPE = "<u2"
FOV_LEN = 2


@pytest.mark.smoke
def test_adjacent(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    task = stitch.stitch_round(
        str(TESTDATA / "input"),
        SHAPE,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        str(tmp_path),
        algorithm="adjacent",
        chunks=(-1, 40, 40),
        layout=LAYOUT,
    )
    dask.compute(task)

    actual = storage.read_array(str(tmp_path))
    expected = tifffile.imread(TESTDATA / "output" / "adjacent.tif")
    assert_eq(actual, expected)
    assert actual.chunks == ((1, 1), (5,), (40, 40, 16), (40, 40, 16))


@pytest.mark.smoke
def test_adjacent_trim(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    task = stitch.stitch_round(
        str(TESTDATA / "input"),
        SHAPE,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        str(tmp_path),
        algorithm="adjacent",
        chunks=(-1, 13, 30),
        layout=LAYOUT,
        trim=((1, 3), 10, (10, -10)),
    )
    dask.compute(task)

    actual = storage.read_array(str(tmp_path))
    expected = tifffile.imread(TESTDATA / "output" / "adjacent_trim.tif")
    assert_eq(actual, expected)
    assert actual.chunks == ((1, 1), (2,), (13, 7), (30, 26))


@pytest.mark.gpu
@pytest.mark.slow
@pytest.mark.parametrize("force_remote", [False, True])
def test_terastitch(tmp_path, testdata_big, force_remote):
    """Test terastitcher processing."""
    processed_path = str(tmp_path / "processed")
    solutions_path = str(tmp_path / "solutions")
    shape = (55, 2048, 2048)

    result = stitch.stitch_round(
        str(testdata_big / "terastitch"),
        shape,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        processed_path=processed_path,
        solutions_path=solutions_path,
        algorithm="terastitch",
        chunks=(128, 512, 512),
        stitch_channel=0,
        stitch_params=(1, 50, 50),
        debug=DEBUG,
        force_remote=force_remote,
        worker_tmp=str(tmp_path),
        use_gpu=True,
    )
    dask.compute(result)

    xml_files = os_lib.listdir(solutions_path)
    expected_xml_files = {
        "CH_0_displproj.xml",
        "CH_0_import.xml",
        "CH_0_placetiles.xml",
        "CH_0_displthres.xml",
        "CH_0_displcompute.xml",
        "CH_0.xml",
        "CH_1.xml",
        "CH_1_import.xml",
        "xml_import.xml",
        "teraconverter.txt",
    }
    assert set(xml_files) == expected_xml_files

    actual = storage.read_array(processed_path)
    assert actual.shape == (2, 55, 3973, 3964)
    assert actual.chunks == (
        (1, 1),
        (55,),
        (512, 512, 512, 512, 512, 512, 512, 389),
        (512, 512, 512, 512, 512, 512, 512, 380),
    )
