"""Tests for the terastitch.py module."""
import pathlib

import dask
import numpy as np
import pytest
import tifffile

from starmap import io, stitch, storage

DEBUG = False
STAINS = {"encoding": ["stain%i" % s for s in range(2)]}
LAYOUT = [[[0, 7], [1, 6]]]
TESTDIR = pathlib.Path(__file__).parent.absolute()
TESTDATA = TESTDIR / "testdata"
RESOLUTION = (1964, 301, 301)
SHAPE = (5, 48, 48)
NUM_CHANNELS = 2
DTYPE = "<u2"
FOV_LEN = 2


@pytest.mark.smoke
def test_adjacent(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    task = stitch.stitch_round(
        str(TESTDATA / "input"),
        RESOLUTION,
        SHAPE,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        1,
        STAINS,
        str(tmp_path),
        algorithm="adjacent",
        chunks=(-1, 40, 40),
        min_chunk_um=0,
        layout=LAYOUT,
    )
    dask.compute(task)

    actual = storage.read_array(str(tmp_path))
    check_metadata(actual)
    expected = tifffile.imread(TESTDATA / "output" / "adjacent.tif")
    np.testing.assert_array_equal(actual.data, expected)
    assert actual.chunks == ((1,), (1, 1), (5,), (40, 40, 16), (40, 40, 16))


@pytest.mark.smoke
def test_adjacent_min_chunk(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    task = stitch.stitch_round(
        str(TESTDATA / "input"),
        RESOLUTION,
        SHAPE,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        1,
        STAINS,
        str(tmp_path),
        algorithm="adjacent",
        chunks=(-1, 40, 40),
        min_chunk_um=5,
        layout=LAYOUT,
    )
    dask.compute(task)

    actual = storage.read_array(str(tmp_path))
    check_metadata(actual)
    expected = tifffile.imread(TESTDATA / "output" / "adjacent.tif")
    np.testing.assert_array_equal(actual.data, expected[..., :80, :80])
    assert actual.chunks == ((1,), (1, 1), (5,), (40, 40), (40, 40))


@pytest.mark.smoke
def test_adjacent_trim(tmp_path):
    """Test "stitch" of a abutting adjacent fovs."""
    task = stitch.stitch_round(
        str(TESTDATA / "input"),
        RESOLUTION,
        SHAPE,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        1,
        STAINS,
        str(tmp_path),
        algorithm="adjacent",
        chunks=(-1, 13, 30),
        min_chunk_um=0,
        layout=LAYOUT,
        trim=((1, 3), 10, (10, -10)),
    )  # shape=(2, 10, 28)
    dask.compute(task)

    actual = storage.read_array(str(tmp_path))
    check_metadata(actual)
    expected = tifffile.imread(TESTDATA / "output" / "adjacent_trim.tif")
    np.testing.assert_array_equal(actual.data, expected)
    assert actual.chunks == ((1,), (1, 1), (2,), (13, 7), (30, 26))


TERASTITCH_TEST_CASES = [
    (False, 0, False, False, (1, 2, 55, 3973, 3964)),
    (False, 0, True, False, (1, 2, 55, 3973, 3964)),
    (False, 0, True, True, (1, 2, 55, 3584, 3584)),
    (True, 0, True, False, (1, 2, 55, 3973, 3964)),
]


@pytest.mark.bigdata
@pytest.mark.gpu
@pytest.mark.slow
@pytest.mark.parametrize(
    "force_remote,stitch_chn,use_gpu,use_min_chunk,expected_shape",
    TERASTITCH_TEST_CASES,
)
def test_terastitch(
    tmp_path,
    testdata_big,
    force_remote,
    stitch_chn,
    use_gpu,
    use_min_chunk,
    expected_shape,
):
    """Test terastitcher processing."""
    processed_path = str(tmp_path / "processed")
    solutions_path = str(tmp_path / "solutions")
    shape = (55, 2048, 2048)

    # If use_min_chunk, set min chunk high enough to skip last xy chunks
    min_chunk_um = 120 if use_min_chunk else 0

    result = stitch.stitch_round(
        str(testdata_big / "stitch_lib_test"),
        RESOLUTION,
        shape,
        NUM_CHANNELS,
        DTYPE,
        FOV_LEN,
        rnd=1,
        coords=STAINS,
        processed_path=processed_path,
        solutions_path=solutions_path,
        algorithm="terastitch",
        chunks=(128, 512, 512),
        min_chunk_um=min_chunk_um,
        stitch_channel=stitch_chn,
        stitch_params=(1, 50, 50),
        debug=DEBUG,
        force_remote=force_remote,
        worker_tmp=str(tmp_path),
        use_gpu=use_gpu,
    )
    dask.compute(result)

    xml_files = io.listdir(solutions_path)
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
    assert actual.shape == expected_shape
    check_metadata(actual)
    if use_min_chunk:
        assert actual.chunks == (
            (1,),
            (1, 1),
            (55,),
            (512, 512, 512, 512, 512, 512, 512),
            (512, 512, 512, 512, 512, 512, 512),
        )
    else:
        assert actual.chunks == (
            (1,),
            (1, 1),
            (55,),
            (512, 512, 512, 512, 512, 512, 512, 389),
            (512, 512, 512, 512, 512, 512, 512, 380),
        )


def check_metadata(actual):
    assert actual.name == "image"
    assert actual.dims == ("round", "channel", "z", "y", "x")
    # Depending on which FOV is accessed for the round, there is a tiny difference in the calculated
    # resolution.
    assert (actual.attrs["resolution"] == [1964, 301, 301]) or (
        actual.attrs["resolution"] == [1964, 302, 302]
    )
    assert actual.attrs["processing"][0]["name"] == "stitch"
    np.testing.assert_equal(actual.coords["round"].values, [1])
    np.testing.assert_equal(actual.coords["channel"].values, [0, 1])
