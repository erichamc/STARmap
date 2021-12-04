"""Tests for tiff_data.py"""
import os
from xmldiff.main import diff_texts

from starmap.storage import tiff_data


def test_create_xml_0(testdata):
    actual = tiff_data.create_xml(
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
    actual = tiff_data.create_xml(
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
