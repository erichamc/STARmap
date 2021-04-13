"""Tests for featurization.measurement."""

import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
from dask.array.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize("chunks", [None, (2, 2, 25, 25, 25)])
def test_measure_signal(positions, image, chunks):
    """Basic tests of measure signal of dots."""
    ddf_array = np.empty(image.numblocks[2:], dtype=object)
    frame = pd.DataFrame(positions, columns=["z", "y", "x"])
    ddf_array[0, 0, 0] = dd.from_pandas(frame, npartitions=1)

    if chunks is not None:
        image = da.asarray(image, chunks=chunks)
    signal = featurization.measure_signal(image, ddf_array, crop=(1, 2, 1))

    expected = [
        [[257, 257, 0, 0], [0, 0, 369, 369]],
        [[424, 0, 424, 0], [0, 452, 0, 452]],
    ]
    expected = np.array(expected, dtype=np.float32)
    assert_eq(signal, expected)
