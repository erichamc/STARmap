"""Tests for feature_hull_join.py."""
import pytest

import dask.dataframe as dd
from dask.dataframe.utils import assert_eq
import numpy as np
import pandas as pd

from starmap import feature_hull_join


@pytest.mark.smoke
@pytest.mark.parametrize('as_dask', [False, True])
def test_sjoin(as_dask):
    """Basic test of join between points and convex hull."""
    pnts = [
        [0.5, 0.5, 0.5],
        [1, 1, 1],
        [2.5, 2.5, 2.5],
        [2.5, 0.5, 0.5],
        [0.5, 0.5, 10],
    ]
    hulls = [
        [[0, 0, 0], [0, 0, 1], [0, 1, 0], [0, 1, 1], [1, 0, 0], [1, 0, 1], [1, 1, 0], [1, 1, 1]],
        [[0, 0, 10], [0, 0, 11], [0, 1, 10], [0, 1, 11], [1, 0, 10], [1, 0, 11], [1, 1, 10], [1, 1, 11]],
        [[2, 0, 0], [2, 0, 1], [2, 1, 0], [2, 1, 1], [3, 0, 0], [3, 0, 1], [3, 1, 0], [3, 1, 1]],
        [[-2, 0, 0], [-2, 0, 1], [-2, 1, 0], [-2, 1, 1], [-3, 0, 0], [-3, 0, 1], [-3, 1, 0], [-3, 1, 1]],
    ]

    hulls_data = [[np.array(p) for p in hull] for hull in hulls]
    df_coords = pd.DataFrame(pnts, columns=['z', 'y', 'x'], index=pd.Index([2, 4, 10, 1, 13], name='feature'))
    df_hull = pd.DataFrame({'hull': hulls_data}, index=pd.Index([42, 56, 94, 102], name='hull_id'))

    df_expected = pd.DataFrame({'hull_id': [42, 42, 56, 94]}, index=pd.Index([2, 4, 13, 1], name='feature'))

    if as_dask:
        ddf_coords = dd.from_pandas(df_coords, npartitions=2)
        ddf_hull = dd.from_pandas(df_hull, npartitions=2)
        df_result = feature_hull_join.dd_sjoin(ddf_coords, ddf_hull)
    else:
        df_result = feature_hull_join.sjoin(df_coords, df_hull)

    assert_eq(df_result, df_expected)
