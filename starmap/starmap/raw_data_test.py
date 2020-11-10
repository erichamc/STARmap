"""Tests for raw_data.py module."""
import pytest

import dask
import numpy as np
import tifffile

from starmap import command
from starmap import raw_data

ROUND_NAME = '2020-02-03_14.16.23_degas_r1_dapi_stitchtest4x4w5pct'


@pytest.mark.smoke
@pytest.mark.bigdata  # Could use a smaller, example, IMS file.
def test_ims_metadata(testdata_big):
    prefix_input = str(testdata_big / 'raw_data_test' / 'ims' / ROUND_NAME)
    metadata = raw_data.ims_metadata(prefix_input)
    assert metadata == raw_data.ImsMetadata(resolution=(1960, 300, 300),
                                            shape=(55, 2048, 2048),
                                            num_channels=2,
                                            dtype='<u2',
                                            fov_len=2)


@pytest.mark.slow(reason='20 seconds')
@pytest.mark.bigdata
def test_ims2tiff(tmp_path, testdata_big):
    prefix_input = str(testdata_big / 'raw_data_test' / 'ims' / ROUND_NAME)
    metadata = raw_data.ims_metadata(prefix_input)
    tasks = raw_data.ims2tiff(prefix_input, metadata, str(tmp_path))
    dask.compute(tasks)

    actual_files = {str(f.relative_to(tmp_path)) for f in tmp_path.rglob('*')}
    expected_files = {
        'CH_0', 'CH_0/CH_0.xml', 'CH_0/F00.tif', 'CH_0/F01.tif', 'CH_1/F00.tif', 'CH_1/F06.tif', 'CH_0/F06.tif', 'CH_1',
        'CH_1/CH_1.xml', 'CH_1/F01.tif', 'CH_0/F07.tif', 'CH_1/F07.tif'
    }
    assert actual_files == expected_files

    for fname in filter(lambda x: x.endswith('.tif'), actual_files):
        data = tifffile.imread(tmp_path / fname)
        assert data.shape == (55, 2048, 2048), fname

    for chn in [0, 1]:
        chn_path = tmp_path / f'CH_{chn}'
        xml_in_path = chn_path / f'CH_{chn}.xml'
        xml_out_path = chn_path / 'out.xml'
        cmd_list = [
            'terastitcher',
            '--test',
            '--volin_plugin=TiledXY|3Dseries',
            f'--projin={xml_in_path}',
            f'--projout={xml_out_path}',
            '--imout_depth=16',
        ]
        command.execute(cmd_list)

        actual_data = tifffile.imread(chn_path / 'test_middle_slice.tif')
        test_file = testdata_big / 'raw_data_test' / 'tiff' / f'test_CH{chn}.tif'
        expected_data = tifffile.imread(str(test_file))
        np.testing.assert_equal(actual_data, expected_data)
