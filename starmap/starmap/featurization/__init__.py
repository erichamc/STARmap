"""Package for detecting and decoding barcoded dots."""

import dask.dataframe as dd
import numpy as np

from starmap.featurization import call, detection, measurement

from .call import call_gene
from .detection import detect_features
from .measurement import measure_signal


def featurize(image, diameter, minmass, separation, crop, barcode_to_gene=None):
    depth = np.max([diameter, separation, crop], axis=0)

    image_detect = image[[0]] if barcode_to_gene is not None else image
    ddf_array = detection.detect_features(
        image_detect, diameter, minmass, separation, depth
    )
    ddf = dd.concat(ddf_array.flatten().tolist())

    signal = measurement.measure_signal(image, ddf_array, crop, depth=depth)

    if barcode_to_gene is not None:
        genes, barcodes, confidences = call.call_gene(signal, barcode_to_gene)
        return ddf, signal, genes, barcodes, confidences
    else:
        return ddf, signal


def featurize_xr(image, diameter_nm, minmass, separation_nm, crop_nm, barcode_to_gene):
    def to_odd_int(x):
        return int(np.ceil(x) // 2 * 2 + 1)

    resolution_zyx = np.array(image.attrs["resolution"])

    diameter = tuple(to_odd_int(v) for v in diameter_nm / resolution_zyx)
    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter = tuple(max(d, 3) for d in diameter)
    separation = tuple(separation_nm / resolution_zyx)
    crop = tuple(to_odd_int(v) for v in crop_nm / resolution_zyx)

    df, signal, genes, barcodes, confidences = featurize(
        image.data, diameter, minmass, separation, crop, barcode_to_gene.data
    )

    return df, signal, genes, barcodes, confidences
