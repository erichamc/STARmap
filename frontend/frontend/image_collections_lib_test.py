"""Tests for image_collections_lib.py module."""

import image_collections_lib as icl


def test_filenames_to_info():
    filenames = [
        '2000-01-01_00.00.00_dataset_name.done',
        '2000-01-01_00.00.00_dataset_name.bat',
        '2000-01-01_00.00.00_dataset_name.xml',
        '2000-01-01_00.00.00_dataset_name_F00_metadata.txt',
        '2000-01-01_00.00.00_dataset_name_F00.ims',
        '2000-01-01_00.00.00_dataset_name_F01.ims',
        '2000-01-01_01.00.00_dataset_name.done',
        '2000-01-01_01.00.00_dataset_name.bat',
        '2000-01-01_01.00.00_dataset_name.xml',
        '2000-01-01_01.00.00_dataset_name_F00_metadata.txt',
        '2000-01-01_01.00.00_dataset_name_F00.ims',
        '2000-01-01_01.00.00_dataset_name_F01.ims',
    ]
    info = icl.filenames_to_info('test_name', 'test_description', filenames)
    assert info == {
        'acquisition_round_list': [{
            'acquisition_round': {
                'round_acquisition_ts': '2000-01-01 00:00:00',
                'round_done_filename': '2000-01-01_00.00.00_dataset_name.done',
                'round_terastitcher_xml_filename': '2000-01-01_00.00.00_dataset_name.xml'
            },
            'acquisition_round_fov_list': [{
                'acquisition_round_fov': {
                    'fov_filename': '2000-01-01_00.00.00_dataset_name_F00.ims'
                }
            }, {
                'acquisition_round_fov': {
                    'fov_filename': '2000-01-01_00.00.00_dataset_name_F01.ims'
                }
            }]
        }, {
            'acquisition_round': {
                'round_acquisition_ts': '2000-01-01 01:00:00',
                'round_done_filename': '2000-01-01_01.00.00_dataset_name.done',
                'round_terastitcher_xml_filename': '2000-01-01_01.00.00_dataset_name.xml'
            },
            'acquisition_round_fov_list': [{
                'acquisition_round_fov': {
                    'fov_filename': '2000-01-01_01.00.00_dataset_name_F00.ims'
                }
            }, {
                'acquisition_round_fov': {
                    'fov_filename': '2000-01-01_01.00.00_dataset_name_F01.ims'
                }
            }]
        }],
        'image_collection': {
            'collection_complete': True,
            'collection_description': 'test_description',
            'collection_name': 'test_name'
        }
    }
