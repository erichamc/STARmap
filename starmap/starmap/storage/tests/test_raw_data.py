"""Tests for raw_data.py module."""
import json
import pathlib

import pytest

from starmap.storage import raw_data

ROUND_NAME = "2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct"


@pytest.mark.smoke
@pytest.mark.bigdata  # Could use a smaller, example, IMS file.
def test_ims_metadata(testdata_big):
    prefix_input = str(testdata_big / "raw_data_test" / "ims" / ROUND_NAME)
    resolution, shape, num_channels, dtype, fov_len = raw_data.ims_metadata(
        prefix_input
    )
    assert resolution == (1960, 300, 300)
    assert shape == (55, 2048, 2048)
    assert num_channels == 2
    assert dtype == "<u2"
    assert fov_len == 2


@pytest.mark.smoke
def test_stitch_params():
    lines = ["--sH=1 --sV=2 --sD=3"]
    assert raw_data._stitch_params(lines) == (3, 2, 1)


@pytest.mark.smoke
def test_stitch_params_raises():
    lines = [""]
    with pytest.raises(raw_data.RawDataError):
        raw_data._stitch_params(lines)


@pytest.mark.smoke
def test_get_config():
    testdir = pathlib.Path(__file__).parent / "testdata"
    actual = raw_data.get_config(str(testdir), "20200910OFC2s2")
    expected = json.load(open(testdir / "20200910OFC2s2_expected.json"))
    assert actual == expected
