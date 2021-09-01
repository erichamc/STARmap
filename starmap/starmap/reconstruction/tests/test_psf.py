import numpy as np

from starmap import reconstruction


def test_create_theoretical_psf_fiji(testdata):
    """Verify the creation of a fiji psf."""
    actual = reconstruction.create_theoretical_psf(
        "fiji",
        wavelengths_nm=[445, 775, 617, 665, 525],
        index=1.365,
        na=0.75,
        diameter_um=(32, 28.8, 28.8),
        resolution_nm=(1000, 300, 300),
    )
    testfile = testdata / "test_create_theoretical_psf_fiji.npz"
    with np.load(testfile) as data:
        expected = data["expected"]
    np.testing.assert_allclose(actual, expected)
