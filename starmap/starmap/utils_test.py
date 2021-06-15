"""Tests for utils.py module."""
import pytest

from starmap import utils


@pytest.mark.smoke
@pytest.mark.parametrize(
    "chunks,min_chunk,expected_shape",
    [
        (((5, 5), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5,), (3,), (1,)), 1000, (5, 3, 1)),
        (((5, 5, 1), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5, 5), (5, 5, 1), (5, 5)), 2, (10, 10, 10)),
        (((5, 5), (5, 5), (5, 5, 1)), 2, (10, 10, 10)),
        (((5, 5), (5, 5), (5, 5)), 2, (10, 10, 10)),
        (((5, 5, 1), (5, 5, 1), (5, 5, 1)), 2, (10, 10, 10)),
    ],
)
def test_trim_small_chunks(chunks, min_chunk, expected_shape):
    shape = utils.trim_small_chunks(chunks, min_chunk)
    assert shape == expected_shape
