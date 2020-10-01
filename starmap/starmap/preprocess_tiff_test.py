"""Tests for preprocess_tiff.py"""
import pathlib
import pytest

import numpy as np
import tifffile

from starmap import preprocess_tiff
from starmap import storage

TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big'


@pytest.mark.gpu
@pytest.mark.bigdata
def test_preprocess_file(tmp_path):
    in_file = TESTDATA_BIG / 'CH_1_F14.tif'
    psf_file = TESTDATA_BIG / 'thick.ijm'
    out_file = tmp_path / 'CH_1_F14_deconv.tif'
    expected_file = TESTDATA_BIG / 'CH_1_F14_deconv_expected.tif'

    psf_arr = storage.read_array(str(psf_file), 'psf').compute()

    preprocess_tiff.preprocess_file(str(in_file),
                                    str(out_file),
                                    psf_arr.sel(channel=[1]),
                                    deconv_depth_psf_multiplier=1.3,
                                    deconv_iters=15,
                                    bg_subtract=110)
    actual = tifffile.imread(out_file)
    expected = tifffile.imread(expected_file)
    np.testing.assert_equal(actual, expected)
