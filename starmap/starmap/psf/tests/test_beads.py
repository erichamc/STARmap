"""Tests for beads.py."""
import pathlib

import numpy as np
from trackpy import artificial

from starmap.psf import beads


def test_calculate_psf():
    np.random.seed(0)

    shape = (50, 50, 50)
    pos = np.array(
        [
            [15, 15, 15],
            [15, 15, 35],
            [15, 35, 15],
            [15, 35, 35],
            [35, 15, 15],
            [35, 15, 35],
            [35, 35, 15],
            [35, 35, 35],
        ]
    )
    img = artificial.draw_spots(shape, pos, size=4, bitdepth=8)

    img += 5  # Poisson background
    img = np.random.poisson(img)
    img += 100  # Non-Poisson background
    img = img.astype(np.uint16)

    result = beads.calculate_psf(img, (13, 13, 13), min_distance=10, num_peaks=4)
    psf, _, _, centers = result

    testdata = pathlib.Path(__file__).parent / "testdata"
    # np.savez_compressed(testdata / 'calculate_psf.npz', psf=psf)

    testdata = np.load(testdata / "calculate_psf.npz")
    psf_expected = testdata["psf"]
    centers_expected = [[34, 15, 35], [15, 14, 15], [15, 16, 35], [15, 35, 34]]

    np.testing.assert_array_equal(centers, centers_expected)
    np.testing.assert_array_equal(psf, psf_expected)
