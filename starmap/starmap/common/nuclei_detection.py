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
        nuclei_detection_median_filter_size_xy
        nuclei_detection_median_filter_size_z
        nuclei_detection_gaussian_filter_sigma_xy
        nuclei_detection_gaussian_filter_sigma_z
        nuclei_detection_threshold_method: 'otsu', 'sigma_clipped', or 'sigma_clipped_hysteresis'
        nuclei_detection_clip_sigma (for sigma_clipped* methods)
        nuclei_detection_hysteresis_lo_sigma (for sigma_clipped_hysteresis)
        nuclei_detection_hysteresis_hi_sigma (for sigma_clipped_hysteresis)
        nuclei_detection_fill_volume
    """
    median_filter_size_xy = params['nuclei_detection_median_filter_size_xy']
    median_filter_size_z = params['nuclei_detection_median_filter_size_z']
    median_filter_size = np.array([median_filter_size_z, median_filter_size_xy, median_filter_size_xy])

    gaussian_filter_sigma_xy = params['nuclei_detection_gaussian_filter_sigma_xy']
    gaussian_filter_sigma_z = params['nuclei_detection_gaussian_filter_sigma_z']
    gaussian_filter_sigma = np.array([gaussian_filter_sigma_z, gaussian_filter_sigma_xy, gaussian_filter_sigma_xy])

    smoothed_data = filter_and_smooth(data, median_filter_size, gaussian_filter_sigma)

    nuclei, threshold_lo, threshold_hi = apply_threshold(smoothed_data, params)

    fill_volume = params['nuclei_detection_fill_volume']
    if fill_volume > 0:
        nuclei = morphology.remove_small_holes(nuclei, fill_volume)
    return smoothed_data, nuclei, threshold_lo, threshold_hi


def filter_and_smooth(data, median_filter_size, gaussian_filter_sigma):
    """Run a median filter followed by a Gaussian filter."""
    data = exposure.rescale_intensity(data.astype(np.float32))

    # Filtering is much faster using dask parallel computations.
    data = da.from_array(data, chunks=256)

    if isinstance(median_filter_size, np.ndarray) or median_filter_size:
        logging.info('Median filter with size=%s', median_filter_size)
        data = ndfilters.median_filter(data, size=median_filter_size)

    if isinstance(gaussian_filter_sigma, np.ndarray) or gaussian_filter_sigma:
        logging.info('Gaussian filter with sigma=%s', gaussian_filter_sigma)
        data = ndfilters.gaussian_filter(data, sigma=gaussian_filter_sigma)

    return data.compute()


def apply_threshold(data, params):
    """Thresholds to segment image, filling in small gaps."""
    method = params['nuclei_detection_threshold_method']
    if method == 'otsu':
        return threshold_otsu(data)
    elif method == 'sigma_clipped':
        clip_sigma = params['nuclei_detection_clip_sigma']
        return threshold_clipped(data, clip_sigma)
    elif method == 'sigma_clipped_hysteresis':
        clip_sigma = params['nuclei_detection_clip_sigma']
        hyst_lo = params['nuclei_detection_hysteresis_lo_sigma']
        hyst_hi = params['nuclei_detection_hysteresis_hi_sigma']
        return threshold_clipped_hysteresis(data, clip_sigma, hyst_lo, hyst_hi)
    raise NucleiDetectionError(f'Unknown segmentation method: {method}')


def threshold_otsu(data):
    """Filters data using OTSU method for fg/bg separation."""
    logging.info('Threshold using otsu')
    threshold = filters.threshold_otsu(data)
    return data > threshold, threshold, threshold


def threshold_clipped(data, clip_sigma):
    """Filters data using sigma-clipping to determine bg characterization."""
    logging.info('Threshold using clipping with sigma=%f', clip_sigma)
    _, _, clip_hi = stats.sigmaclip(data, clip_sigma, clip_sigma)
    return data > clip_hi, clip_hi, clip_hi


def threshold_clipped_hysteresis(data, clip_sigma, hysteresis_lo_sigma, hysteresis_hi_sigma):
    """Filters data, lowering treshold for pixels near fg, using sigma-clipping for bg characterization."""
    logging.info("""Threshold using clipping with hysteresis:
sigma=%f
hysteresis_lo_sigma=%f
hysteresis_hi_sigma=%f""", clip_sigma, hysteresis_lo_sigma, hysteresis_hi_sigma)
    _, clip_lo, clip_hi = stats.sigmaclip(data, clip_sigma, clip_sigma)
    bg_mean = (clip_lo + clip_hi) / 2
    bg_sigma = (clip_hi - clip_lo) / (2 * clip_sigma)
    hysteresis_lo = bg_mean + hysteresis_lo_sigma * bg_sigma
    hysteresis_hi = bg_mean + hysteresis_hi_sigma * bg_sigma
    logging.info('Hysteresis thresholds: %f, %f', hysteresis_lo, hysteresis_hi)
    return filters.apply_hysteresis_threshold(data, hysteresis_lo, hysteresis_hi), hysteresis_lo, hysteresis_hi
