"""Package for detecting and decoding barcoded dots."""

import dask.dataframe as dd
import numpy as np
import xarray as xr

from . import call, detection, measurement


def featurize(image, diameter, minmass, separation, crop, detect_first_round=False):
    depth = np.max([diameter, crop], axis=0) // 2
    depth = np.max([depth, separation], axis=0)
    depth = depth.astype(np.int64)

    image_detect = image[[0]] if detect_first_round else image
    ddf_array = detection.detect_features(
        image_detect, diameter, minmass, separation, depth
    )
    ddf_coords = dd.concat(ddf_array.flatten().tolist())
    ddf_signal = measurement.measure_signal(image, ddf_array, crop, depth=depth)
    return ddf_coords, ddf_signal


def featurize_xr(image, diameter_nm, minmass, separation_nm, crop_nm):
    def to_odd_int(x):
        return int(np.ceil(x) // 2 * 2 + 1)

    resolution_zyx = np.array(image.attrs["resolution"])

    diameter = tuple(to_odd_int(v) for v in diameter_nm / resolution_zyx)
    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter = tuple(max(d, 3) for d in diameter)
    separation = tuple(separation_nm / resolution_zyx)
    crop = tuple(to_odd_int(v) for v in crop_nm / resolution_zyx)

    ddf_coords, ddf_signal = featurize(image.data, diameter, minmass, separation, crop)

    ddf_coords[["round_detected", "channel_detected"]]
    ddf_signal[["round", "channel"]]

    return ddf_coords, ddf_signal


def featurize_combinatorial(
    image, diameter, minmass, separation, crop, barcode2gene, confidence_threshold
):
    ddf, signal = featurize(
        image, diameter, minmass, separation, crop, detect_first_round=True
    )
    genes, barcode, confidence = call.call_gene(signal, barcode2gene)
    ddf["gene"] = genes
    ddf["num_bad_calls"] = np.count_nonzero(confidence < confidence_threshold, axis=1)
    return ddf, signal, barcode, confidence


def featurize_combinatorial_xr(
    image,
    diameter_nm,
    minmass,
    separation_nm,
    crop_nm,
    barcode_to_gene,
    confidence_threshold,
):
    def to_odd_int(x):
        return int(np.ceil(x) // 2 * 2 + 1)

    resolution_zyx = np.array(image.attrs["resolution"])

    diameter = tuple(to_odd_int(v) for v in diameter_nm / resolution_zyx)
    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter = tuple(max(d, 3) for d in diameter)
    separation = tuple(separation_nm / resolution_zyx)
    crop = tuple(to_odd_int(v) for v in crop_nm / resolution_zyx)

    ddf, signal, barcode, confidence = featurize_combinatorial(
        image.data,
        diameter,
        minmass,
        separation,
        crop,
        barcode_to_gene,
        confidence_threshold,
    )

    signal = xr.DataArray(
        signal,
        dims=("feature", "round", "channel"),
        coords={"round": image["round"], "channel": image["channel"]},
    )
    barcode = xr.DataArray(
        barcode, dims=("feature", "round"), coords={"round": image["round"]}
    )
    confidence = xr.DataArray(
        confidence, dims=("feature", "round"), coords={"round": image["round"]}
    )

    return ddf, signal, barcode, confidence
