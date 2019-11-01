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
        'acquisition_round_list': [
            {'acquisition_round': {'acquisition_ts': '2000-01-01 00:00:00',
                                   'dapi_channel': 4,
                                   'round_done_filename': '2000-01-01_00.00.00_dataset_name.done',
                                   'terastitcher_xml_filename': '2000-01-01_00.00.00_dataset_name.xml'},
             'acquisition_round_fov_list': [{'fov_filename': '2000-01-01_00.00.00_dataset_name_F00.ims'},
                                            {'fov_filename': '2000-01-01_00.00.00_dataset_name_F01.ims'}]},
            {'acquisition_round': {'acquisition_ts': '2000-01-01 01:00:00',
                                   'dapi_channel': 4,
                                   'round_done_filename': '2000-01-01_01.00.00_dataset_name.done',
                                   'terastitcher_xml_filename': '2000-01-01_01.00.00_dataset_name.xml'},
             'acquisition_round_fov_list': [{'fov_filename': '2000-01-01_01.00.00_dataset_name_F00.ims'},
                                            {'fov_filename': '2000-01-01_01.00.00_dataset_name_F01.ims'}]},
            ],
            'image_collection': {'collection_complete': True,
                                 'collection_description': 'test_description',
                                 'collection_name': 'test_name',
                                 'voxel_x_nm': 1200,
                                 'voxel_y_nm': 1200,
                                 'voxel_z_nm': 2000,}
    }