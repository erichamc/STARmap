"""Package for detecting and decoding barcoded dots."""

import dask.dataframe as dd
import numpy as np

from starmap.featurization import call, detection, measurement

from .call import call_gene
from .detection import detect_features
from .measurement import measure_signal


def featurize(image, diameter, minmass, separation, crop, detect_first_round=False):
    depth = np.max([diameter, separation, crop], axis=0)
    image_detect = image[[0]] if detect_first_round else image
    ddf_array = detection.detect_features(
        image_detect, diameter, minmass, separation, depth
    )
    signal = measurement.measure_signal(image, ddf_array, crop, depth=depth)
    ddf = dd.concat(ddf_array.flatten().tolist())
    return ddf, signal


def featurize_combinatorial(image, diameter, minmass, separation, crop, barcode2gene):
    ddf, signal = featurize(
        image, diameter, minmass, separation, crop, detect_first_round=True
    )
    genes, barcodes, confidences = call.call_gene(signal, barcode2gene)
    ddf["gene"] = genes
    return ddf, signal, barcodes, confidences


def featurize_combinatorial_xr(
    image, diameter_nm, minmass, separation_nm, crop_nm, barcode_to_gene
):
    def to_odd_int(x):
        return int(np.ceil(x) // 2 * 2 + 1)

    resolution_zyx = np.array(image.attrs["resolution"])

    diameter = tuple(to_odd_int(v) for v in diameter_nm / resolution_zyx)
    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter = tuple(max(d, 3) for d in diameter)
    separation = tuple(separation_nm / resolution_zyx)
    crop = tuple(to_odd_int(v) for v in crop_nm / resolution_zyx)

    ddf, signal, barcodes, confidences = featurize_combinatorial(
        image.data, diameter, minmass, separation, crop, barcode_to_gene.data
    )

    return ddf, signal, barcodes, confidences
