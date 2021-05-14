import numpy as np
import pandas as pd
import pytest

from starmap import storage


@pytest.mark.smoke
def test_pd_conversion():
    """Verify serialization/deserialization of dataframes."""
    arr = np.array([1, 2, 3], dtype=np.float32)
    frame = pd.DataFrame({"a": [1], "b": [arr]})
    value = storage.pd_to_bytes(frame)
    frame_read = storage.bytes_to_pd(value)
    pd.testing.assert_frame_equal(frame, frame_read)
