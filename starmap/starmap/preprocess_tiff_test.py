"""Tests for preprocess_tiff.py"""
import pathlib
import pytest

import numpy as np
import tifffile

from starmap import preprocess_tiff
from starmap import storage

TESTDATA = pathlib.Path(__file__).parent / 'testdata' / 'preprocess_tiff_test'


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_file(tmp_path):
    psf_file = TESTDATA / 'psf'
    psf_arr = storage.read_array(str(psf_file)).compute()

    expected_file = TESTDATA / 'output.tif'
    expected = tifffile.imread(expected_file)

    in_file = TESTDATA / 'input.tif'
    out_file = tmp_path / 'output.tif'

    preprocess_tiff.preprocess_file(str(in_file),
                                    str(out_file),
                                    psf_arr,
                                    channel=0,
                                    deconv_depth_psf_multiplier=1.3,
                                    deconv_iters=15,
                                    bg_subtract=110)
    actual = tifffile.imread(out_file)

    np.testing.assert_equal(actual, expected)
