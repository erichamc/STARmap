import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
from dask.array.utils import assert_eq

from starmap import storage


@pytest.mark.smoke
def test_pd_conversion():
    """Verify serialization/deserialization of dataframes."""
    arr = np.array([1, 2, 3], dtype=np.float32)
    frame = pd.DataFrame({"a": [1], "b": [arr]})
    value = storage.pd_to_bytes(frame)
    frame_read = storage.bytes_to_pd(value)
    pd.testing.assert_frame_equal(frame, frame_read)


@pytest.mark.smoke
def test_write_array_regions(tmp_path):
    """Verify basic writing by region works."""
    tmp_path = str(tmp_path)

    arr = da.array(np.array([1, 2]))
    tasks = storage.write_array(arr, tmp_path, regions=[(slice(0, 1),), (slice(1, 2),)])

    dask.compute(tasks[1])
    part = storage.read_array(tmp_path)
    assert_eq(part, np.array([0, 2]))

    dask.compute(tasks[0])
    full = storage.read_array(tmp_path)
    assert_eq(full, np.array([1, 2]))
