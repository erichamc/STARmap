"""Tests for the terastitcher_xml.py module."""
import os
from pathlib import Path

import numpy as np

from . import terastitcher_xml

TEST_DATA_DIR = Path(__file__).resolve().parent / 'testdata'


def test_extract_layout():
    """Basic test that extract layout correctly re-arranges the layout on an example xml file."""
    data = open(os.path.join(TEST_DATA_DIR, 'terastitcher_3x4.xml')).read()
    actual = terastitcher_xml.extract_layout(data)
    expected = np.array([
        [11, 6, 5, 0],
        [10, 7, 4, 1],
        [9, 8, 3, 2],
    ])
    assert (actual == expected).all()
