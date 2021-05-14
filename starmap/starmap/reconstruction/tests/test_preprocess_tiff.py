import pathlib

import numpy as np
import pytest
import tifffile

from starmap import storage
from starmap.reconstruction import preprocess_tiff


@pytest.mark.smoke
@pytest.mark.gpu
def test_preprocess_file(tmp_path):
    testdata = pathlib.Path(__file__).parent / "testdata"

    psf_file = testdata / "psf"
    psf = storage.read_array(str(psf_file))
    psf = psf[0].data.compute()

    in_file = testdata / "input.tif"
    out_file = tmp_path / "output.tif"

    preprocess_tiff.preprocess_tiff(
        str(in_file),
        str(out_file),
        zoom_xy=1.05,
        pixel_rescale_xy=2,
        pixel_step_z=2,
        deconv_psf=psf,
        deconv_depth_psf_multiplier=1.3,
        deconv_iters=5,
        bg_subtract=110,
    )
    actual = tifffile.imread(out_file)
    expected_file = testdata / "output.tif"
    # tifffile.imwrite(expected_file, actual)
    expected = tifffile.imread(expected_file)
    np.testing.assert_array_equal(actual, expected)
