"""Tests for the terastitcher_xml.py module."""
import os
from pathlib import Path

import numpy as np
import pytest

from starmap import terastitcher_xml

TEST_DATA_DIR = Path(__file__).resolve().parent / "testdata"


@pytest.mark.smoke
def test_extract_coords():
    xml = """<TeraStitcher volume_format="TiledXY|3Dseries" input_plugin="tiff3D">
    <ref_sys ref1="-2" ref2="1" ref3="3" />
    <voxel_dims V="-0.3" H="0.3" D="1.96" />
</TeraStitcher>
    """
    ref_sys, vxl_dims = terastitcher_xml.extract_coords(xml)
    assert ref_sys == [-2, 1, 3]
    assert vxl_dims == [-0.3, 0.3, 1.96]


@pytest.mark.smoke
def test_extract_layout():
    """Basic test that extract layout correctly re-arranges the layout on an example xml file."""
    data = open(os.path.join(TEST_DATA_DIR, "terastitcher_3x4.xml")).read()
    actual = terastitcher_xml.extract_layout(data)
    expected = np.array(
        [
            [11, 6, 5, 0],
            [10, 7, 4, 1],
            [9, 8, 3, 2],
        ]
    )
    assert (actual == expected).all()


@pytest.mark.smoke
def test_extract_spacing():
    data = open(os.path.join(TEST_DATA_DIR, "terastitcher_3x4.xml")).read()
    origin, displacement = terastitcher_xml.extract_spacing(data)
    assert origin == (0.0, 0.0, 0.0)
    assert displacement == (0.0, -555.9, 555.9)


@pytest.mark.smoke
def test_extract_resolution():
    data = open(os.path.join(TEST_DATA_DIR, "terastitcher_3x4.xml")).read()
    resolution = terastitcher_xml.extract_resolution(data)
    assert resolution == (1160, 1210, 1210)
