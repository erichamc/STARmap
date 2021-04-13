"""Tests for feature_hull_join.py."""
import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from dask.dataframe.utils import assert_eq

from starmap import feature_segment_join


@pytest.fixture(name="segment")
def segment_fixture():
    segment = np.zeros((8, 8, 8), dtype=np.int64)
    segment[2, 3, 4] = 1
    segment[5, 7, 6] = 2
    segment[3, 0, 1] = 4
    return segment


@pytest.fixture(name="segment_xr")
def segment_xr_fixture(segment):
    segment = da.from_array(segment)
    return xr.DataArray(segment, dims=["z", "y", "x"])


@pytest.fixture(name="frame")
def frame_fixture():
    pnts = [
        [2.5, 3.9, 4.2],  # segment 1
        [2.5, 3.9, 5.2],  # outside segment 1
        [0.5, 2.3, 5.8],  # no segment
        [3.2, 0.1, 1.5],  # segment 4
        [5.5, 4.9, 2.1],  # no segment
    ]
    features = [8, 35, 67, 42, 0]
    return pd.DataFrame(
        pnts, columns=["z", "y", "x"], index=pd.Index(features, name="feature")
    )


@pytest.fixture(name="df_expected")
def df_expected_fixutre():
    return pd.DataFrame({"segment_id": [1, 4]}, index=pd.Index([8, 42], name="feature"))


@pytest.mark.smoke
def test_join_no_partition(frame, segment_xr, df_expected):
    """Basic test of multi-chunk join between points and segment images."""
    ddf_coords = dd.from_pandas(frame, npartitions=1)
    ddf_actual = feature_segment_join.join(ddf_coords, segment_xr)
    assert_eq(ddf_actual, df_expected)


@pytest.mark.smoke
def test_join_partition(frame, segment_xr, df_expected):
    """Basic test of multi-chunk join between points and segment images."""

    df_list = [
        frame[(frame.z < 4) & (frame.y < 4) & (frame.x < 4)],
        frame[(frame.z < 4) & (frame.y < 4) & (frame.x > 4)],
        frame[(frame.z < 4) & (frame.y > 4) & (frame.x < 4)],
        frame[(frame.z < 4) & (frame.y > 4) & (frame.x > 4)],
        frame[(frame.z > 4) & (frame.y < 4) & (frame.x < 4)],
        frame[(frame.z > 4) & (frame.y < 4) & (frame.x > 4)],
        frame[(frame.z > 4) & (frame.y > 4) & (frame.x < 4)],
        frame[(frame.z > 4) & (frame.y > 4) & (frame.x > 4)],
    ]
    ddf_list = [dask.delayed(lambda x: x)(df) for df in df_list]
    ddf_coords = dd.from_delayed(ddf_list, meta=df_list[0])
    segment_xr = segment_xr.chunk(4)
    ddf_actual = feature_segment_join.join(ddf_coords, segment_xr)
    assert_eq(ddf_actual, df_expected)


@pytest.mark.smoke
def test_join_chunk(frame, segment, df_expected):
    """Basic test of join between points and segment images."""
    offsets = np.zeros(3)
    df_actual = feature_segment_join.join_chunk(frame, segment, offsets)
    pd.testing.assert_frame_equal(df_actual, df_expected)


@pytest.mark.smoke
def test_join_chunk_oob0():
    """Verify an error is thrown when chunk is not aligned with dataframe."""
    offsets = np.array([2, 4, 6])
    pnts = [
        [3, 7, 8],
        [1, 5, 8],  # oob
    ]
    frame = pd.DataFrame(pnts, columns=["z", "y", "x"], index=pd.Index([1, 2]))
    chunk = np.zeros((4, 4, 4))
    with pytest.raises(ValueError):
        feature_segment_join.join_chunk(frame, chunk, offsets)


@pytest.mark.smoke
def test_join_chunk_oob1():
    """Verify an error is thrown when chunk is not aligned with dataframe."""
    offsets = np.array([2, 4, 6])
    pnts = [
        [3, 7, 8],
        [3, 5, 10],  # oob
    ]
    frame = pd.DataFrame(pnts, columns=["z", "y", "x"], index=pd.Index([1, 2]))
    chunk = np.zeros((4, 4, 4))
    with pytest.raises(ValueError):
        feature_segment_join.join_chunk(frame, chunk, offsets)
