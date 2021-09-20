import pytest

from starmap.utils import os_lib


@pytest.mark.smoke
def test_split_gcs():
    bucket, path = os_lib.split_gcs("gs://abc/def")
    assert bucket == "abc"
    assert path == "def"

    bucket, path = os_lib.split_gcs("gs://abc/def/ghi")
    assert bucket == "abc"
    assert path == "def/ghi"

    with pytest.raises(ValueError):
        os_lib.split_gcs("/tmp/foo")

    with pytest.raises(ValueError):
        os_lib.split_gcs("bar")

    with pytest.raises(ValueError):
        os_lib.split_gcs("gs:/abc/def")
