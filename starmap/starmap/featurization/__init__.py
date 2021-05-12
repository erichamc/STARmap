"""Package for detecting and decoding barcoded dots."""

import dask.dataframe as dd
import numpy as np
import pandas as pd
import xarray as xr

from . import call, detection, measurement


def featurize(
    image, diameter, minmass, separation, crop, detect_first_round_only=False
):
    """Run dot detection and measurement on a 5-d image.

    Parameters
    -----------
    image: dask.Array with dims (round, channel, z, y, x)
        Image intensity.
    diameter: tuple of length 3
        Rough diameter of dots.
    minmass: float
        The `trackpy` parameter for minimum dot intensity.
    separation: tuple of length 3
        Minimum separation between dots
    crop: tuple of length 3
        Size of area to measure dot intensity.
    detect_first_round_only: bool
        If True, run detection only on initial round.  Otherwise, run detection on all rounds.
    """
    # Depth must be large enough to accomodate the radial size of the expected
    # dot size, as well as the crop area used for measuring dot intensity.
    depth = np.max([diameter, crop], axis=0) // 2

    # Depth must also be large enough to reject neighboring dots closer than the
    # separation.
    depth = np.max([depth, separation], axis=0)
    depth = depth.astype(np.int64)

    image_detect = image[[0]] if detect_first_round_only else image
    ddf_array = detection.detect_features(
        image_detect, diameter, minmass, separation, depth
    )
    ddf_coords = dd.concat(ddf_array.flatten().tolist())
    ddf_signal = measurement.measure_signal(image, ddf_array, crop, depth=depth)
    return ddf_coords, ddf_signal


def featurize_xr(
    image, diameter_nm, minmass, separation_nm, crop_nm, detect_first_round_only=False
):
    resolution_nm = image.attrs["resolution"]
    diameter_px, separation_px, crop_px = convert_nm_to_px(
        resolution_nm, diameter_nm, separation_nm, crop_nm
    )
    ddf_coords, ddf_signal = featurize(
        image.data,
        diameter_px,
        minmass,
        separation_px,
        crop_px,
        detect_first_round_only,
    )

    # The outputs so far as based on the underlying dask array, within indexing
    # from zero round and channel.  Need to remap them to the real round/channel
    # values.
    def update(df, column, mapping):
        mapping_series = pd.Series(mapping, dtype=df[column].dtype)
        df[column] = df[column].map(mapping_series)

    rounds = image["round"].values
    channels = image["channel"].values

    update(ddf_coords, "round_detected", rounds)
    update(ddf_coords, "channel_detected", channels)
    update(ddf_signal, "round", rounds)
    update(ddf_signal, "channel", channels)

    return ddf_coords, ddf_signal


def featurize_combinatorial(
    image, diameter, minmass, separation, crop, barcode_to_gene, confidence_threshold
):
    ddf_coords, ddf_signal = featurize(
        image, diameter, minmass, separation, crop, detect_first_round=True
    )
    ddf_gene, ddf_barcode = call.call_gene(
        ddf_signal, barcode_to_gene, confidence_threshold
    )
    return ddf_coords, ddf_signal, ddf_gene, ddf_barcode


def featurize_combinatorial_xr(
    image,
    diameter_nm,
    minmass,
    separation_nm,
    crop_nm,
    barcode_to_gene,
    confidence_threshold,
):
    ddf_coords, ddf_signal = featurize_xr(
        image,
        diameter_nm,
        minmass,
        separation_nm,
        crop_nm,
        detect_first_round_only=True,
    )
    ddf_gene, ddf_barcode = call.call_gene(
        ddf_signal, barcode_to_gene, confidence_threshold
    )
    return ddf_coords, ddf_signal, ddf_gene, ddf_barcode


def convert_nm_to_px(resolution_nm, diameter_nm, separation_nm, crop_nm):
    """Converts the featurization parameters to pixels, based on the 3d voxel resolution.

    Parameters may be either length 1 or length 3.
    """
    assert len(resolution_nm) == 3, "Resolution must have length 3"
    resolution_nm = np.asarray(resolution_nm)

    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter_px = tuple(max(3, to_odd_int(d)) for d in diameter_nm / resolution_nm)
    separation_px = tuple(separation_nm / resolution_nm)
    # Crop size must be an odd integer.
    crop_px = tuple(to_odd_int(v) for v in crop_nm / resolution_nm)

    return diameter_px, separation_px, crop_px


def to_odd_int(x):
    """Returns the smallest odd integer larger than `x`."""
    return int(np.ceil(x) // 2 * 2 + 1)
