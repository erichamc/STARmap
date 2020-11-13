"""Tests for feature_hull_join.py."""
import pytest

import numpy as np
import pandas as pd

from starmap import feature_hull_join


@pytest.mark.smoke
def test_sjoin():
    """Basic test of join between points and convex hull."""
    pnts = [
        [0.5, 0.5, 0.5],
        [1, 1, 1],
        [2, 2, 2],
    ]
    hulls = [
        [[0, 0, 0], [0, 0, 1], [0, 1, 0], [0, 1, 1], [1, 0, 0], [1, 0, 1], [1, 1, 0], [1, 1, 1]],
        [[2, 0, 0], [2, 0, 1], [2, 1, 0], [2, 1, 1], [3, 0, 0], [3, 0, 1], [3, 1, 0], [3, 1, 1]],
    ]

    hulls_data = [[np.array(p) for p in hull] for hull in hulls]
    df_coords = pd.DataFrame(pnts, columns=['x', 'y', 'z'], index=pd.Index([2, 4, 10], name='feature'))
    df_hull = pd.DataFrame({'convex_hull': hulls_data}, index=pd.Index([42, 94], name='cell_id'))

    df_join = feature_hull_join.sjoin(df_coords, df_hull)

    df_expected = pd.DataFrame([[42], [42]], columns=['cell_id'], index=pd.Index([2, 4], name='feature'))
    pd.testing.assert_frame_equal(df_join, df_expected)
