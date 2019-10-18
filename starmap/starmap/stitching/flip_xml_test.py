import numpy as np
import os
from pathlib import Path

from starmap.stitching import flip_xml


TEST_DATA_DIR = Path(__file__).resolve().parent / 'testdata'

def test_extract_layout():
    data = open(os.path.join(TEST_DATA_DIR, 'terastitcher_3x4.xml')).read()
    actual = flip_xml.extract_layout(data)
    expected = np.array([
        [11, 6, 5, 0],
        [10, 7, 4, 1],
        [ 9, 8, 3, 2],
    ])
    assert (actual == expected).all()
    
