"""Tests for convex_hull.py"""
import dask.array as da
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from skimage import draw

from starmap import segmentation
from starmap.segmentation import convex_hull


@pytest.mark.smoke
@pytest.mark.parametrize("do_dask", [True, False])
def test_find_hulls_2d(do_dask):
    segments = np.zeros((10, 10), dtype=np.int64)
    circle = draw.disk((4, 4), 4)
    segments[circle] = 1

    if do_dask:
        segments = da.from_array(segments, chunks=5)
        df_actual = segmentation.find_hulls(segments, (4, 4)).compute()
    else:
        df_actual = convex_hull.find_hulls_chunk(segments)

    hull = np.array([[6, 7], [2, 7], [1, 6], [1, 2], [2, 1], [6, 1], [7, 2], [7, 6]])
    df_expected = pd.DataFrame({"hull": [hull]}, index=pd.Index([1], name="hull_id"))

    pd.testing.assert_frame_equal(df_actual, df_expected)


@pytest.mark.smoke
@pytest.mark.parametrize("do_dask", [True, False])
def test_find_hulls_2d_multi(do_dask):
    segments = np.zeros((20, 20), dtype=np.int64)

    # Order matters, since later disks overwrite newer ones.
    circle = draw.disk((3, 4), 3)
    segments[circle] = 4
    circle = draw.disk((9, 5), 4)
    segments[circle] = 2
    circle = draw.disk((12, 12), 4)
    segments[circle] = 3

    if do_dask:
        segments = da.from_array(segments, chunks=10)
        df_actual = segmentation.find_hulls(segments, (4, 3)).compute()
    else:
        df_actual = convex_hull.find_hulls_chunk(segments)

    hull_2 = np.array(
        [[11, 8], [7, 8], [6, 7], [6, 3], [7, 2], [11, 2], [12, 3], [12, 7]]
    )
    hull_3 = np.array(
        [[14, 15], [10, 15], [9, 14], [9, 10], [10, 9], [14, 9], [15, 10], [15, 14]]
    )
    hull_4 = np.array([[1, 2], [5, 2], [5, 6], [1, 6]])
    df_expected = pd.DataFrame(
        {"hull": [hull_2, hull_3, hull_4]}, index=pd.Index([2, 3, 4], name="hull_id")
    )

    pd.testing.assert_frame_equal(df_actual, df_expected, check_like=True)


@pytest.mark.smoke
@pytest.mark.parametrize("do_dask", [True, False])
def test_find_hulls_chunk_3d(do_dask):
    segments = np.zeros((15, 15, 15), dtype=np.int64)
    ellipsoid = draw.ellipsoid(2, 1, 3)
    segments[2:9, 3:8, 1:10] = ellipsoid * 2

    if do_dask:
        segments = da.from_array(segments, chunks=5)
        df_actual = segmentation.find_hulls(segments, (3, 3, 3)).compute()
    else:
        df_actual = convex_hull.find_hulls_chunk(segments)

    hull = np.array(
        [
            [
                [3, 5, 5],
                [4, 5, 3],
                [4, 5, 7],
                [5, 4, 5],
                [5, 5, 2],
                [5, 5, 8],
                [5, 6, 5],
                [6, 5, 3],
                [6, 5, 7],
                [7, 5, 5],
            ]
        ]
    )
    df_expected = pd.DataFrame({"hull": [hull]}, index=pd.Index([2], name="hull_id"))

    pd.testing.assert_frame_equal(df_actual, df_expected)


@pytest.mark.smoke
def test_find_hulls_chunk_arr():
    segments = np.zeros((1, 1, 16, 16, 16), dtype=np.int64)
    ellipsoid = draw.ellipsoid(2, 1, 3)
    segments[0, 0, 2:9, 3:8, 1:10] = ellipsoid * 2

    segments_arr = xr.DataArray(
        segments,
        dims=["round", "channel", "z", "y", "x"],
        attrs={"resolution": [1000, 1000, 1000]},
    )
    segments_arr = segments_arr.chunk(8)
    df_actual = segmentation.find_hulls_arr(
        segments_arr, diameter_um=2, footprint_nm=1000, iterations=1
    ).compute()

    hull = np.array(
        [
            [
                [3, 5, 5],
                [4, 5, 3],
                [4, 5, 7],
                [5, 4, 5],
                [5, 5, 2],
                [5, 5, 8],
                [5, 6, 5],
                [6, 5, 3],
                [6, 5, 7],
                [7, 5, 5],
            ]
        ]
    )
    df_expected = pd.DataFrame({"hull": [hull]}, index=pd.Index([2], name="hull_id"))

    pd.testing.assert_frame_equal(df_actual, df_expected)
