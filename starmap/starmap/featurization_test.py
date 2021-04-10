"""Tests for registration.py"""
import itertools
import pathlib

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import pyarrow as pa
import pytest
from trackpy.artificial import draw_spots
import xarray as xr

from starmap import featurization

TESTDATA = pathlib.Path(__file__).parent / 'testdata'

barcode_map_0 = {'00': 'geneA', '01': 'geneB', '10': 'geneC'}
barcode_map_1 = {'44': 'geneA', '45': 'geneB', '54': 'geneC'}
barcode_dtype_0 = pd.CategoricalDtype(['00', '01', '10', '11'])
barcode_dtype_1 = pd.CategoricalDtype(['44', '45', '54', '55'])
gene_dtype_all = pd.CategoricalDtype(['geneA', 'geneB', 'geneC'])
empty_dtype = pd.CategoricalDtype([])


@pytest.fixture(name='img')
def img_fixture():  # pylint: disable=unused-argument
    """Fixture to create rounds of a dataset containing barcoded dots."""
    shape = (50, 50, 50)
    pos = np.array([[5, 14, 28], [8, 24, 11], [8, 26, 29], [44, 41, 29]])

    # Different dots appear in different rounds/channels.
    # Name implies imgRC, where R=round and C=channel
    img00 = draw_spots(shape, pos[np.array([0, 1])], size=2, noise_level=3, bitdepth=16) + 35
    img01 = draw_spots(shape, pos[np.array([2, 3])], size=3, noise_level=3, bitdepth=16) + 100
    img10 = draw_spots(shape, pos[np.array([0, 2])], size=4, noise_level=3, bitdepth=16) + 35
    img11 = draw_spots(shape, pos[np.array([1, 3])], size=5, noise_level=3, bitdepth=16) + 100
    return np.stack([[img00, img01], [img10, img11]])


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features(img):
    """Test to verify parallization works."""
    img = da.from_array(img).rechunk({3: 25, 4: 25})
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'], attrs={'resolution': [200, 100, 100]})
    df_coords, df_signal = featurization.extract_features_arr(arr,
                                                              minmass=50000,
                                                              diameter_nm=500,
                                                              separation_nm=400,
                                                              crop_nm=200,
                                                              barcode_map=barcode_map_0,
                                                              confidence_threshold=5)
    df_coords, df_signal = dask.compute(df_coords, df_signal)

    check_frame(df_coords, 'extract_features_coords.csv', barcode_dtype_0)
    check_frame(df_signal, 'extract_features_signal.csv', barcode_dtype_0)


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features_empty_barcode_map(img):
    """Test to verify parallization works."""
    img = da.from_array(img).rechunk({3: 25, 4: 25})
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'], attrs={'resolution': [200, 100, 100]})
    df_coords, df_signal = featurization.extract_features_arr(arr,
                                                              minmass=50000,
                                                              diameter_nm=500,
                                                              separation_nm=400,
                                                              crop_nm=200,
                                                              barcode_map={},
                                                              confidence_threshold=5)
    df_coords, df_signal = dask.compute(df_coords, df_signal)

    check_frame(df_coords, 'extract_features_empty_barcode_coords.csv', barcode_dtype_0, empty_dtype)
    check_frame(df_signal, 'extract_features_signal.csv', barcode_dtype_0, empty_dtype)


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima found in any frame:UserWarning:trackpy.feature')
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features_no_barcode(img):
    """Test to verify parallization works with no barcoding."""
    img = da.from_array(img).rechunk({3: 25, 4: 25})
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'], attrs={'resolution': [200, 100, 100]})
    df_coords, df_signal = featurization.extract_features_arr(arr,
                                                              minmass=50000,
                                                              diameter_nm=500,
                                                              separation_nm=400,
                                                              crop_nm=200)
    df_coords, df_signal = dask.compute(df_coords, df_signal)

    check_frame(df_coords, 'extract_features_no_barcode_coords.csv', barcode_dtype_0)
    check_frame(df_signal, 'extract_features_no_barcode_signal.csv', barcode_dtype_0)


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features_to_arrow(tmp_path, img):
    """Test to verify writing to arrow works with explicit schema."""
    img = da.from_array(img).rechunk({3: 25, 4: 25})
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'], attrs={'resolution': [200, 100, 100]})
    df_coords, _ = featurization.extract_features_arr(arr,
                                                      minmass=50000,
                                                      diameter_nm=500,
                                                      separation_nm=400,
                                                      crop_nm=200,
                                                      barcode_map=barcode_map_0,
                                                      confidence_threshold=5)
    # The schema parameter is necessary for object columns if any of the underlying dataframes is empty.
    df_coords.to_parquet(tmp_path, engine='pyarrow', schema={'confidence': pa.list_(pa.float32())})
    df_coords_read = dd.read_parquet(tmp_path).compute()
    check_frame(df_coords_read, 'extract_features_coords.csv', barcode_dtype_0)


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima found in any frame:UserWarning:trackpy.feature')
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features_min_size(img):
    """Verify that the calculate feature pixel size is greater than the underlying smoothing:

    In earlier code versions, the following would fail with the following:
        ValueError: The smoothing length scale must be larger than the noise length scale.
    """
    img = da.from_array(img)
    arr = xr.DataArray(img, dims=['round', 'channel', 'z', 'y', 'x'], attrs={'resolution': [1000, 600, 600]})
    df_coords, df_signal = featurization.extract_features_arr(arr,
                                                              minmass=50000,
                                                              diameter_nm=1000,
                                                              separation_nm=1000,
                                                              crop_nm=1000,
                                                              barcode_map=barcode_map_0,
                                                              confidence_threshold=5)
    df_coords, df_signal = dask.compute(df_coords, df_signal)


@pytest.mark.smoke
def test_extract_features_block(img):
    """Test to verify basic functionality on single chunk of data."""
    df_coords, df_signal = featurization.extract_features_block(img,
                                                                block_idx=0,
                                                                offsets=(0, 0, 0, 0, 0),
                                                                depth=(0, 0, 0, 0, 0),
                                                                minmass=50000,
                                                                diameter=(3, 5, 5),
                                                                separation=(2, 4, 4),
                                                                crop=(1, 3, 3),
                                                                barcode_map=barcode_map_0,
                                                                confidence_threshold=5,
                                                                barcode_dtype=barcode_dtype_0,
                                                                gene_dtype=gene_dtype_all)

    check_frame(df_coords, 'extract_features_block_coords.csv', barcode_dtype_0)
    check_frame(df_signal, 'extract_features_block_signal.csv', barcode_dtype_0)


@pytest.mark.smoke
@pytest.mark.filterwarnings('ignore:No maxima survived mass- and size-based filtering:UserWarning:trackpy.feature')
def test_extract_features_block_no_barcode(img):
    """Test to functionality without barcoding on single chunk of data."""
    df_coords, df_signal = featurization.extract_features_block(img,
                                                                block_idx=0,
                                                                offsets=(0, 0, 0, 0, 0),
                                                                depth=(0, 0, 0, 0, 0),
                                                                minmass=50000,
                                                                diameter=(3, 5, 5),
                                                                separation=(2, 4, 4),
                                                                crop=(1, 3, 3))

    check_frame(df_coords, 'extract_features_block_no_barcode_coords.csv')
    check_frame(df_signal, 'extract_features_block_no_barcode_signal.csv')  # Signal is no different.


@pytest.mark.smoke
def test_extract_features_coord_maps(img):
    """Test channels get mapped properly."""
    arr = xr.DataArray(img,
                       dims=['round', 'channel', 'z', 'y', 'x'],
                       coords={
                           'round': [3, 4],
                           'channel': [4, 5]
                       },
                       attrs={'resolution': [200, 100, 100]})
    df_coords, df_signal = featurization.extract_features_arr(arr,
                                                              minmass=50000,
                                                              diameter_nm=500,
                                                              separation_nm=400,
                                                              crop_nm=200,
                                                              barcode_map=barcode_map_1,
                                                              confidence_threshold=5)
    df_coords, df_signal = dask.compute(df_coords, df_signal)

    check_frame(df_coords, 'extract_features_coord_maps_coords.csv', barcode_dtype_1)
    check_frame(df_signal, 'extract_features_coord_maps_signal.csv', barcode_dtype_1)


def check_frame(df, fname_expected, barcode_dtype=None, gene_dtype=gene_dtype_all):
    # CSV files don't save numpy array columns well.
    # TODO: Figure out how to test confidence with csv files.
    if 'confidence' in df.columns:
        df = df.drop(columns='confidence')

    fname_expected = TESTDATA / fname_expected

    # Uncomment to rewrite testdata.
    df.to_csv(fname_expected, float_format='%.2f')

    dtypes = {
        'mass': np.float64,
        'signal': np.float64,
        'round_detected': np.int8,
        'channel_detected': np.int8,
        'round': np.int8,
        'channel': np.int8
    }
    if barcode_dtype and gene_dtype:
        dtypes.update({'nbad': np.int8, 'barcode': barcode_dtype, 'gene': gene_dtype})

    df_expected = pd.read_csv(fname_expected, index_col='feature', dtype=dtypes)
    pd.testing.assert_frame_equal(df, df_expected, check_exact=False, atol=0.01)


@pytest.mark.parametrize('signal, chan_expected, confidence_expected', [
    ([10., 11., 19., 5.], 2, 5.23),
    ([10., 19., 19., 5.], 1, 3.01),
    ([0, 10, 0, 0], 1, np.inf),
    ([0, 0, 0, 0], 'N', -1),
])
@pytest.mark.smoke
def test_calc_confidence(signal, chan_expected, confidence_expected):
    chan, confidence = featurization.calc_confidence(np.array(signal, dtype=np.float64))
    assert chan == chan_expected
    assert confidence == pytest.approx(confidence_expected, abs=0.01)


@pytest.mark.smoke
def test_sort_and_max_idx_4():
    """Check every permutation of fast sort."""
    for values_tuple in itertools.permutations([1, 2, 3, 4]):
        values = np.array(values_tuple)
        expected_max_idx = values.argmax()

        max_idx = featurization.sort_and_max_idx_4(values)

        assert max_idx == expected_max_idx, values_tuple
        np.testing.assert_equal(values, [4, 3, 2, 1], err_msg=str(values_tuple))
