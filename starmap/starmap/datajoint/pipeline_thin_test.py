"""Tests for thin section pipeline."""

import os
import pytest

import numpy as np

from starmap.common import cloud_volume


@pytest.fixture(name='schema')
def _schema():
    assert os.environ['DJ_DB_PREFIX'] == 'test', 'Environment is not setup for testing'
    import pipeline_thin  # pylint: disable=import-outside-toplevel
    yield pipeline_thin
    pipeline_thin.SCHEMA.drop(force=True)


def test_schema(schema, fs):  # pylint: disable=invalid-name
    """Basic test of the thin section pipeline."""
    fs.create_dir('/fov_data')
    fs.create_dir('/output_data')
    fs.create_dir('/tmp_dir')

    schema.MicroscopeSetup.insert1({'microscope_setup_name': 'test_microscrope_setup_name'})
    schema.ImageCollection.insert1({
        'collection_name': 'test_collection_name',
        'collection_description': '',
        'collection_complete': True
    })
    for rnd in range(2):
        rnd_key = {
            'collection_name': 'test_collection_name',
            'round': rnd,
        }
        rnd_dict = {
            **rnd_key, 'round_acquisition_ts': '1970-01-01 00:00:00',
            'round_done_filename': f'{rnd}.done',
            'round_terastitcher_xml_filename': f'{rnd}.xml'
        }
        schema.AcquisitionRound.insert1(rnd_dict)
        for fov in range(3):
            fov_key = {**rnd_key, 'fov': fov}
            fov_dict = {**fov_key, 'fov_filename': f'{rnd}_{fov}.ims'}
            schema.AcquisitionRound.Fov.insert1(fov_dict)

            fov_path = f'/fov_data/cv_{rnd}_{fov}'
            data = np.zeros((2, 5, 5, 5))
            data[:, 2, 2, 2] = 1
            cloud_volume.create(data, [1, 1, 1], fov_path, f'data_{rnd}_{fov}')
            cv_fov_dict = {
                **fov_key,
                'fov_path': fov_path,
            }
            schema.CloudVolumeFov.insert1(cv_fov_dict, allow_direct_insert=True)
    schema.ImageCollectionMetadata.insert1(
        {
            'collection_name': 'test_collection_name',
            'voxel_size_z_nm': 1,
            'voxel_size_y_nm': 1,
            'voxel_size_x_nm': 1
        },
        allow_direct_insert=True)
    schema.Environment.insert1({'parameter': 'output_data_dir', 'value': '/output_data'})
    schema.Environment.insert1({'parameter': 'worker_tmp_dir', 'value': '/tmp_dir'})

    schema.DeconvolvedFovParams.insert1({'deconvolved_params_id': 1, 'deconvolved_method': 'no_deconvolution'})
    schema.ProcessingParams.insert1({'processing_params_name': 'test_processing_params', 'deconvolved_params_id': 1})
    schema.Processing.insert1({
        'collection_name': 'test_collection_name',
        'processing_params_name': 'test_processing_params'
    })

    schema.DeconvolvedFov.populate()
    schema.RegisteredFovStack.populate()

    result = schema.DeconvolvedFov.fetch(order_by=['round', 'fov'])
    assert len(result) == 6
    assert result[0]['deconvolved_fov_path'] == '/fov_data/cv_0_0'
    assert result[1]['deconvolved_fov_path'] == '/fov_data/cv_0_1'
    assert result[2]['deconvolved_fov_path'] == '/fov_data/cv_0_2'
    assert result[3]['deconvolved_fov_path'] == '/fov_data/cv_1_0'
    assert result[4]['deconvolved_fov_path'] == '/fov_data/cv_1_1'
    assert result[5]['deconvolved_fov_path'] == '/fov_data/cv_1_2'

    result = schema.RegisteredFovStack.fetch()
    assert len(result) == 3
