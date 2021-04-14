import dask
import numpy as np
from dask.array.utils import assert_eq as da_assert_eq
from dask.dataframe.utils import assert_eq as ddf_assert_eq
import pytest

from starmap import featurization


@pytest.mark.smoke
def test_featurization(image, df_detect0, signal_measure):
    diameter = (9, 9, 9)
    minmass = 1000
    separation = (9, 9, 9)
    crop = (3, 3, 3)
    bc2g = [["gene00", "gene01"], ["gene10", "gene11"]]

    result = featurization.featurize(image, diameter, minmass, separation, crop, bc2g)
    df, signal, genes, barcodes, confidences = dask.compute(*result)

    df = df.sort_values(["round_detected", "channel_detected", "z", "y", "x"])
    df = df.reset_index(drop=True)
    ddf_assert_eq(df, df_detect0, atol=0.1)

    da_assert_eq(signal, signal_measure)

    genes_expected = ["gene01", "gene00", "gene10", "gene11"]
    da_assert_eq(genes, genes_expected)

    barcodes_expected = [[0, 1], [0, 0], [1, 0], [1, 1]]
    da_assert_eq(barcodes, barcodes_expected)

    inf = np.inf
    confidences_expected = [[inf, inf], [inf, inf], [inf, inf], [inf, inf]]
    da_assert_eq(confidences, confidences_expected)
