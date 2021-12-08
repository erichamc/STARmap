"""Tests for raw_data.py module."""
import json
import os
import pathlib
from xmldiff.main import diff_texts

import pytest

from starmap.storage import raw_data


ROUND_NAME = "2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct"


@pytest.mark.smoke
def test_ims_metadata(testdata_big):
    prefix_input = str(testdata_big / "raw_data" / "ims")
    mdata = raw_data.ims_metadata(prefix_input, ROUND_NAME)
    assert mdata.layout == [[[7, 0], [6, 1]]]
    assert mdata.resolution == (1960, 300, 300)
    assert mdata.shape == (55, 2048, 2048)
    assert mdata.num_channels == 2
    assert mdata.dtype == "<u2"
    assert mdata.fov_len == 2
    assert mdata.stitch_params == (1, 50, 50)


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


def test_create_xml_0(testdata):
    actual = raw_data.create_xml(
        "20190716_ofc36_thinsection",
        [[11, 6, 5, 0], [10, 7, 4, 1], [9, 8, 3, 2]],
        (461, 461),
        (1160, 1210, 1210),
        mech_displacement_yx=(-555.9, 555.9),
    )
    actual = actual.encode("utf8")

    expected = open(os.path.join(testdata, "test_tiff_0.xml")).read()
    expected = expected.encode("utf8")

    diff = diff_texts(actual, expected)
    assert diff == []


def test_create_xml_1(testdata):
    actual = raw_data.create_xml(
        prefix="testacq_round0_2020-02-03_14.16.23",
        layout_yx=[[7, 0], [6, 1]],
        displacement_yx=(1946, 1946),
        resolution_zyx=(1960, 300, 300),
        n_chans=2,
        mech_displacement_yx=(-586.7, 586.7),
    )
    actual = actual.encode("utf8")

    expected = open(os.path.join(testdata, "test_tiff_1.xml")).read()
    expected = expected.encode("utf8")

    diff = diff_texts(actual, expected)
    assert diff == []


def test_tiff_metadata():
    raw_metadata = {
        "imaging": {
            "optics": {
                "objective_magnification": 20,
                "index_of_refraction": 1.365,
                "numerical_aperture": 0.75,
            },
            "voxel_dimensions_nm": {"z": 1000, "y": 300, "x": 300},
            "image_size_px": {"z": 80, "y": 2048, "x": 2048},
            "data_type": "<u2",
        },
        "lasers": {
            "laserA": {"wavelength_nm": 400, "power_mW": 1},
            "laserB": {"wavelength_nm": 700, "power_mW": 1},
            "laserC": {"wavelength_nm": 550, "power_mW": 1},
            "laserD": {"wavelength_nm": 600, "power_mW": 1},
            "laserE": {"wavelength_nm": 500, "power_mW": 1},
        },
        "filters": {
            "filterA": {"wavelength_peak_nm": 445},
            "filterB": {"wavelength_peak_nm": 775},
            "filterC": {"wavelength_peak_nm": 617},
            "filterD": {"wavelength_peak_nm": 665},
            "filterE": {"wavelength_peak_nm": 525},
        },
        "channels": [
            {"camera": "cameraA", "laser": "laserA", "filter": "filterA"},
            {"camera": "cameraB", "laser": "laserB", "filter": "filterB"},
            {"camera": "cameraA", "laser": "laserC", "filter": "filterC"},
            {"camera": "cameraB", "laser": "laserD", "filter": "filterD"},
            {"camera": "cameraA", "laser": "laserE", "filter": "filterE"},
        ],
        "layout": {
            "step_size_um": {"z": 100, "y": 200, "x": 200},
            "step_size_error_um": {"z": 1, "y": 1, "x": 1},
            "ordering": [
                [[0, 11, 12, 23], [3, 8, 15, 20], [4, 7, 16, 19]],
                [[1, 10, 13, 22], [2, 9, 14, 21], [5, 6, 17, 18]],
            ],
        },
    }

    actual = raw_data._tiff_metadata(raw_metadata)

    assert actual.layout == [
        [[0, 11, 12, 23], [3, 8, 15, 20], [4, 7, 16, 19]],
        [[1, 10, 13, 22], [2, 9, 14, 21], [5, 6, 17, 18]],
    ]

    assert actual.resolution == (1000, 300, 300)
    assert actual.shape == (80, 2048, 2048)
    assert actual.num_channels == 5
    assert actual.dtype == "<u2"
    assert actual.fov_len == 5
    assert actual.stitch_params == (1, 1, 1)
