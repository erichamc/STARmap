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
        Lengths of the sides of a volume to measure dot intensity.
    detect_first_round_only: bool
        If True, run detection only on initial round.  Otherwise, run detection on all rounds.
        Used for combinatorial data.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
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
    """Run dot detection and measurement on a 5-d xarray array.

    The important metadata information is:
    - round numbers in the channel coordinate
    - channel numbers in the channel coordinate
    - resolution (in .attr["resolution"])

    Parameters
    -----------
    image: xr.DataArray with dims (round, channel, z, y, x)
        Image intensity.
    diameter_nm: float
        Rough diameter of dots.
    minmass: float
        The `trackpy` parameter for minimum dot intensity.
    separation_nm: float
        Minimum separation between dots
    crop_nm: float
        Length of a cube in which to measure dot intensity.
    detect_first_round_only: bool
        If True, run detection only on initial round.  Otherwise, run detection on all rounds.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    """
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

    rounds = image["round"].values
    channels = image["channel"].values

    # The outputs so far as based on the underlying dask array, within indexing
    # from zero round and channel.  Need to remap them to the real round/channel
    # values.
    remap_column(ddf_coords, "round_detected", rounds)
    remap_column(ddf_coords, "channel_detected", channels)
    remap_column(ddf_signal, "round", rounds)
    remap_column(ddf_signal, "channel", channels)

    return ddf_coords, ddf_signal


def featurize_combinatorial(
    image, diameter, minmass, separation, crop, barcode_to_gene, confidence_threshold
):
    """Run dot detection, dot measurment, and barcode calling on a 5-d image.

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
        Lengths of the sides of a volume to measure dot intensity.
    barcode_to_gene: dict
        Mapping from an integer string of channel numbers (i.e. "12052") to a gene name.
    confidence_threshold: float
        Minimum confidence value to consider a base call "good".
        See `measurement` module for details.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    ddf_gene: dask.DataFrame
        Gene call per feature.
        Index is "feature"
        Columns are "gene", "num_bad_calls"
    ddf_barcode: dask.DataFrame
        Base call per feature-round.
        Index is "feature"
        Columns are "round", "call", "confidence"
    """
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
    """Run dot detection, dot measurment, and barcode calling on a 5-d image.

    Parameters
    -----------
    image: dask.Array with dims (round, channel, z, y, x)
        Image intensity.
    diameter_nm: float
        Rough diameter of dots.
    minmass: float
        The `trackpy` parameter for minimum dot intensity.
    separation_nm: float
        Minimum separation between dots
    crop_nm: float
        Length of a cube in which to measure dot intensity.
    barcode_to_gene: dict
        Mapping from an integer string of channel numbers (i.e. "12052") to a gene name.
    confidence_threshold: float
        Minimum confidence value to consider a base call "good".
        See `measurement` module for details.

    Returns
    -------
    ddf_coords : dask.DataFrame
        Coordinate information about detected dots.
        Columns are z, y, x, mass, round_detected, channel_detected
        Index is feature
    ddf_signal: dask.DataFrame
        Signal measurement for each dot in ddf_array.
        Index matches ddf_array
        Columns are "round", "channel", "signal"
    ddf_gene: dask.DataFrame
        Gene call per feature.
        Index is "feature"
        Columns are "gene", "num_bad_calls"
    ddf_barcode: dask.DataFrame
        Base call per feature-round.
        Index is "feature"
        Columns are "round", "call", "confidence"
    """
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


def remap_column(df, column, indices):
    series = pd.Series(indices, dtype=df[column].dtype)
    df[column] = df[column].map(series)
    return df
