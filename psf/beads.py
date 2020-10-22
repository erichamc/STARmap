"""Utility for estimating PSF from an image of beads."""

import numpy as np
from scipy import ndimage
from skimage.feature import peak_local_max
from skimage.registration import phase_cross_correlation


def calculate_psf(beads_img, shape, min_distance=1, num_peaks=np.inf):
    """Extract postage around beads, align, and create median PSF.

    Parameters
    ----------
    beads_img : ndarray
        Image containing blobs representing diffraction-limited objects.
    shape: : tuple of ints with size beads_img.ndim
        Desired dimensions of the final psf image
    min_distance : int
        Minimum separation of beads.  Useful if beads overcrowd the image.
    num_peaks : int
        Number of peaks to return.  Peaks with the largest flux are returned.

    Returns
    -------
    psf : ndarray of shape `shape`
        Estimate for the PSF that generated the beads images
    stamps_orig : ndarray of shape (num_peaks,) + shape
        Array of postage stamps around each peak
    stamps_registered : ndarray of shape (num_peaks,) + shape
        Array of postage stamps around each peak, after registering to first image
    centers : ndarray of shape (num_peaks, beads_img.ndim)
        Array of peak coordinates in original image
    """
    assert beads_img.ndim == len(shape)
    shape = np.asarray(shape)

    centers = peak_local_max(beads_img,
                             min_distance=min_distance,
                             num_peaks=num_peaks)

    stamps_orig = extract_stamps(beads_img, centers, shape)
    stamps_reg = register(stamps_orig)

    psf = np.median(stamps_reg, axis=0)

    return psf, stamps_orig, stamps_reg, centers


def extract_stamps(img, centers, shape):
    full_shape = (len(centers), ) + tuple(shape)
    lower = shape // 2
    upper = shape - lower
    stamps = np.empty(full_shape, dtype=img.dtype)
    for idx, center in enumerate(centers):
        edges = zip(center - lower, center + upper)
        slices = tuple(slice(b, e) for b, e in edges)
        stamps[idx] = img[slices]
    return stamps


def register(stamps, upsample=0.1):
    registered = np.empty_like(stamps)
    registered[0] = stamps[0]  # First image is reference.
    for idx in range(1, stamps.shape[0]):
        shift, _, _ = phase_cross_correlation(stamps[0],
                                              stamps[idx],
                                              upsample_factor=upsample)
        registered[idx] = ndimage.shift(stamps[idx], shift)
    return registered
