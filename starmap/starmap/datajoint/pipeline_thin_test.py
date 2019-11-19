"""Tests for thin section pipeline."""

import pytest


@pytest.fixture(name='schema')
def _schema():
    import pipeline_thin  # pylint: disable=import-outside-toplevel
    yield pipeline_thin
    pipeline_thin.SCHEMA.drop(force=True)


def test_schema(schema, fs):
    """Basic test of the thin section pipeline."""
    fs.create_dir('/cloud_volume')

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
        for fov in range(2):
            fov_key = {**rnd_key, 'fov': fov}
            fov_dict = {**fov_key, 'fov_filename': f'{rnd}_{fov}.ims'}
            schema.AcquisitionRound.Fov.insert1(fov_dict)

            fov_path = f'/cloud_volume/cv_{rnd}_{fov}'
            cv_fov_dict = {
                **fov_key,
                'fov_path': fov_path,
            }
            schema.CloudVolumeFov.insert1(cv_fov_dict, allow_direct_insert=True)

    schema.DeconvolvedFovParams.insert1({'deconvolved_params_id': 1, 'deconvolved_method': 'no_deconvolution'})
    schema.Processing.insert1({'collection_name': 'test_collection_name', 'deconvolved_params_id': 1})

    schema.DeconvolvedFov.populate()

    result = schema.DeconvolvedFov.fetch(order_by=['round', 'fov'])
    assert len(result) == 4
    assert result[0]['deconvolved_fov_path'] == '/cloud_volume/cv_0_0'
    assert result[1]['deconvolved_fov_path'] == '/cloud_volume/cv_0_1'
    assert result[2]['deconvolved_fov_path'] == '/cloud_volume/cv_1_0'
    assert result[3]['deconvolved_fov_path'] == '/cloud_volume/cv_1_1'
