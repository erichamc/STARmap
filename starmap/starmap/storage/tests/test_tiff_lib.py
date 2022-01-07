"""Tests for tiff_lib.py module."""
import os

import pytest
from xmldiff.main import diff_texts

from starmap.storage import tiff_lib


@pytest.mark.smoke
def test_create_xml_0(testdata):
    actual = tiff_lib.create_xml(
        [[11, 6, 5, 0], [10, 7, 4, 1], [9, 8, 3, 2]],
        (461, 461),
        (1160, 1210, 1210),
        bytes_per_chan=2,
    )
    actual = actual.encode("utf8")

    expected = open(os.path.join(testdata, "test_tiff_0.xml")).read()
    expected = expected.encode("utf8")

    diff = diff_texts(actual, expected)
    assert diff == []


@pytest.mark.smoke
def test_create_xml_1(testdata):
    actual = tiff_lib.create_xml(
        layout_yx=[[7, 0], [6, 1]],
        displacement_yx=(1946, 1946),
        resolution_zyx=(1960, 300, 300),
        bytes_per_chan=2,
    )
    actual = actual.encode("utf8")

    expected = open(os.path.join(testdata, "test_tiff_1.xml")).read()
    expected = expected.encode("utf8")

    diff = diff_texts(actual, expected)
    assert diff == []


@pytest.mark.smoke
def test_tiff_metadata():
    raw_metadata = {
        "imaging": {
            "optics": {
                "objective_magnification": 20,
                "index_of_refraction": 1.365,
                "numerical_aperture": 0.75,
            },
            "voxel_dimensions_nm": {"z": 1000, "y": 100, "x": 100},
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

    actual = tiff_lib._tiff_metadata(raw_metadata)

    assert actual.layout == [
        [[0, 11, 12, 23], [3, 8, 15, 20], [4, 7, 16, 19]],
        [[1, 10, 13, 22], [2, 9, 14, 21], [5, 6, 17, 18]],
    ]

    assert actual.resolution == (1000, 100, 100)
    assert actual.shape == (80, 2048, 2048)
    assert actual.num_channels == 5
    assert actual.dtype == "<u2"
    assert actual.fov_len == 4
    assert actual.stitch_params == (1, 10, 10)
    assert actual.displacement == (100.0, 2000.0, 2000.0)
    assert actual.wavelengths_nm == (445, 775, 617, 665, 525)
    assert actual.objective_magnification == 20
    assert actual.index_of_refraction == 1.365
    assert actual.numerical_aperture == 0.75
