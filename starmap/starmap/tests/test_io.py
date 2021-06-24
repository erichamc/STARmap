import pytest

from starmap import io


@pytest.mark.smoke
def test_split_gcs():
    bucket, path = io.split_gcs("gs://abc/def")
    assert bucket == "abc"
    assert path == "def"

    bucket, path = io.split_gcs("gs://abc/def/ghi")
    assert bucket == "abc"
    assert path == "def/ghi"

    with pytest.raises(ValueError):
        io.split_gcs("/tmp/foo")

    with pytest.raises(ValueError):
        io.split_gcs("bar")

    with pytest.raises(ValueError):
        io.split_gcs("gs:/abc/def")
