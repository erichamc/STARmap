"""Tests for segmentation.py module."""
import dask
import dask.array as da
import numpy as np
import pytest
import tifffile
from dask.array.utils import assert_eq

from starmap import segmentation

UPDATE_TESTDATA = False


@pytest.mark.gpu
@pytest.mark.slow(reason="35 seconds")
@pytest.mark.parametrize(
    "image,sigma,chunked,expected",
    [
        ("80x224x224_input", None, False, "80x224x224_expected"),
        ("80x224x224_input", (1, 3, 3), False, "80x224x224_expected_smooth"),
        ("80x224x448_input", None, True, "80x224x448_expected"),
    ],
)
def test_segment_nucleus(testdata_big, image, sigma, chunked, expected):
    """Tests segmentation on dask array."""
    data_image = read(testdata_big, image)

    if chunked:
        data_image = data_image.rechunk({2: 224})

    data_actual = segmentation.segment_nucleus(
        data_image,
        "cyto",
        diameter=(10, 30, 30),
        sigma=sigma,
        fast_mode=True,
    )

    if chunked:
        with dask.config.set(scheduler="synchronous"):
            data_actual = data_actual.compute()
    else:
        data_actual = data_actual.compute()

    if UPDATE_TESTDATA:
        write(testdata_big, expected, data_actual)

    data_expected = read(testdata_big, expected)
    assert_eq(data_actual, data_expected)


@pytest.mark.gpu
@pytest.mark.slow(reason="35 seconds")
@pytest.mark.parametrize(
    "sigma,expected", [(None, "expected"), ((1, 3, 3), "filter_expected")]
)
def test_segment_cell(testdata_big, sigma, expected):
    """Tests cell segmentation on dask array."""
    data_cell = read(testdata_big, "cell_80x224x224_input_rna")
    data_nucleus = read(testdata_big, "cell_80x224x224_input_dapi")

    data_actual = segmentation.segment_cell(
        data_cell,
        data_nucleus,
        diameter=(10, 30, 30),
        sigma=sigma,
        fast_mode=True,
    )

    if UPDATE_TESTDATA:
        write(testdata_big, f"cell_80x224x224_{expected}", data_actual)

    data_expected = read(testdata_big, f"cell_80x224x224_{expected}")
    assert_eq(data_actual, data_expected)


@pytest.mark.gpu
@pytest.mark.slow(reason="25 seconds")
def test_segment_bug():
    """Tests segmentation for a bug that was found for certain parameters."""
    shape = (8, 32, 32)
    chunks = (5, 16, 16)

    image = da.zeros(shape, dtype=np.uint16, chunks=chunks)
    actual = segmentation.segment_nucleus(
        image, "cyto", diameter=(1, 5, 5), fast_mode=True, iou_depth=1
    )
    assert actual.shape == shape
    with dask.config.set(scheduler="synchronous"):
        actual = actual.compute()
    assert actual.shape == shape


def read(testdata, fname):
    data = tifffile.imread(testdata / f"segment_{fname}.tiff")
    return da.from_array(data)


def write(testdata, fname, data):
    tifffile.imwrite(
        testdata / f"segment_{fname}.tiff", data, compression=("DEFLATE", 9)
    )
