"""Tests for featurization.measurement."""
import numpy as np
import pytest
from dask.array.utils import assert_eq

from starmap import featurization


@pytest.mark.smoke
@pytest.mark.parametrize(
    "use_chunks, depth", [(False, None), (False, (1, 1, 1)), (True, (1, 1, 1))]
)
def test_measure_signal(
    positions, image, df_detect0, signal_measure, use_chunks, depth
):
    """Basic tests of measure signal of dots."""

    if use_chunks:
        image = image.rechunk({2: 25, 3: 25, 4: 25})
        ddf_array = np.empty((2, 2, 2), dtype=object)

        def cut(df, dim, idx):
            df = df[(df[dim] > (25 * idx)) & (df[dim] < (25 * (idx + 1)))]
            df.loc[:, f"{dim}_chunk"] = df[f"{dim}_chunk"] - 25 * idx
            return df

        for z in range(2):
            dfz = cut(df_detect0, "z", z)
            for y in range(2):
                dfy = cut(dfz, "y", y)
                for x in range(2):
                    ddf_array[z, y, x] = cut(dfy, "x", x)
    else:
        ddf_array = np.empty((1, 1, 1), dtype=object)
        ddf_array[0, 0, 0] = df_detect0

    signal = featurization.measure_signal(image, ddf_array, crop=(3, 3, 3), depth=depth)
    assert_eq(signal, signal_measure)
