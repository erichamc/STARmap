"""Library for detecting nuclei in DAPI images."""

import logging

import dask.array as da
from dask_image import ndfilters
import numpy as np
from scipy import stats
from skimage import exposure
from skimage import filters
from skimage import morphology


class NucleiDetectionError(Exception):
    """Error that occurs during nuclei detection."""


def run(data, params):
    """Run nuclei segmentation algorithm.

    Args:
      data: 3d greyscale image as an numpy array.
      params: dictionary of algorithm parameters:
        nuc_seg_median_filter_size
        nuc_seg_gaussian_filter_sigma
        nuc_seg_threshold_method: 'otsu', 'sigma_clipped', or 'sigma_clipped_hysteresis'
        nuc_seg_clip_sigma (for sigma_clipped* methods)
        nuc_seg_hysteresis_lo_sigma (for sigma_clipped_hysteresis)
        nuc_seg_hysteresis_hi_sigma (for sigma_clipped_hysteresis)
    """
    median_filter_size = params['nuc_seg_median_filter_size']
    gaussian_filter_sigma = params['nuc_seg_gaussian_filter_sigma']
    data = filter_and_smooth(data, median_filter_size, gaussian_filter_sigma)

    data = apply_threshold(data, params)

    fill_radius = params['nuc_seg_fill_radius']
    data = fill_holes(data, fill_radius)
    return data


def filter_and_smooth(data, median_filter_size, gaussian_filter_sigma):
    """Run a median filter followed by a Gaussian filter."""
    data = exposure.rescale_intensity(data.astype(np.float))

    # Filtering is much faster using dask parallel computations.
    data = da.from_array(data, chunks=256)

    if isinstance(median_filter_size, np.ndarray) or median_filter_size:
        logging.info('Median filter with size=%d', median_filter_size)
        data = ndfilters.median_filter(data, size=median_filter_size)

    if isinstance(gaussian_filter_sigma, np.ndarray) or gaussian_filter_sigma:
        logging.info('Gaussian filter with sigma=%d', gaussian_filter_sigma)
        data = ndfilters.gaussian_filter(data, sigma=gaussian_filter_sigma)

    return data.compute()


def apply_threshold(data, params):
    """Thresholds to segment image, filling in small gaps."""
    method = params['nuc_seg_threshold_method']
    if method == 'otsu':
        return threshold_otsu(data)
    elif method == 'sigma_clipped':
        clip_sigma = params['nuc_seg_clip_sigma']
        return threshold_clipped(data, clip_sigma)
    elif method == 'sigma_clipped_hysteresis':
        clip_sigma = params['nuc_seg_clip_sigma']
        hyst_lo = params['nuc_seg_hysteresis_lo_sigma']
        hyst_hi = params['nuc_seg_hysteresis_hi_sigma']
        return threshold_clipped_hysteresis(data, clip_sigma, hyst_lo, hyst_hi)
    raise NucleiDetectionError(f'Unknown segmentation method: {method}')


def fill_holes(data, fill_radius):
    """Fills gaps in nuclei segments."""
    if fill_radius:
        fill_size = (4.0 / 3.0) * np.pi * (fill_radius**3)
        logging.info('Filling holes of size=%f', fill_size)
        return morphology.remove_small_holes(data, fill_size)
    return data


def threshold_otsu(data):
    """Filters data using OTSU method for fg/bg separation."""
    logging.info('Threshold using otsu')
    threshold = filters.threshold_otsu(data)
    return data > threshold


def threshold_clipped(data, clip_sigma):
    """Filters data using sigma-clipping to determine bg characterization."""
    logging.info('Threshold using clipping with sigma=%f', clip_sigma)
    _, _, clip_hi = stats.sigmaclip(data, clip_sigma, clip_sigma)
    return data > clip_hi


def threshold_clipped_hysteresis(data, clip_sigma, hysteresis_lo_sigma,
                                 hysteresis_hi_sigma):
    """Filters data, lowering treshold for pixels near fg, using sigma-clipping for bg characterization."""
    logging.info(
        """Threshold using clipping with hysteresis:
sigma=%f
hysteresis_lo_sigma=%f
hysteresis_hi_sigma=%f""", clip_sigma, hysteresis_lo_sigma,
        hysteresis_hi_sigma)
    _, clip_lo, clip_hi = stats.sigmaclip(data, clip_sigma, clip_sigma)
    bg_mean = (clip_lo + clip_hi) / 2
    bg_sigma = (clip_hi - clip_lo) / (2 * clip_sigma)
    hysteresis_lo = bg_mean + hysteresis_lo_sigma * bg_sigma
    hysteresis_hi = bg_mean + hysteresis_hi_sigma * bg_sigma
    logging.info('Hysteresis thresholds: %f - %f', hysteresis_lo,
                 hysteresis_hi)
    return filters.apply_hysteresis_threshold(data, hysteresis_lo,
                                              hysteresis_hi)
