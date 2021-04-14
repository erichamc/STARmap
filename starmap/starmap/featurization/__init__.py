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
