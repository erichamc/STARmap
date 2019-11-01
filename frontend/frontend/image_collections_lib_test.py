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
    ic_data, file_data_list = icl.filenames_to_info('test_name', 'test_description', filenames)
    assert ic_data == {'collection_complete': True,
                       'collection_description': 'test_description',
                       'collection_name': 'test_name',
                       'voxel_x_nm': 1000,
                       'voxel_y_nm': 1000,
                       'voxel_z_nm': 1000}
    assert file_data_list == [({'acquisition_ts': '2000-01-01 00:00:00',
                                'collection_name': 'test_name',
                                'dapi_channel': 4,
                                'round': 0,
                                'round_done_filename': '2000-01-01_00.00.00_dataset_name.done',
                                'terastitcher_xml_filename': '2000-01-01_00.00.00_dataset_name.xml'},
                               [{'collection_name': 'test_name',
                                 'fov': 0,
                                 'fov_filename': '2000-01-01_00.00.00_dataset_name_F00.ims',
                                 'round': 0},
                                {'collection_name': 'test_name',
                                 'fov': 1,
                                 'fov_filename': '2000-01-01_00.00.00_dataset_name_F01.ims',
                                 'round': 0}]),
                               ({'acquisition_ts': '2000-01-01 01:00:00',
                                'collection_name': 'test_name',
                                'dapi_channel': 4,
                                'round': 1,
                                'round_done_filename': '2000-01-01_01.00.00_dataset_name.done',
                                'terastitcher_xml_filename': '2000-01-01_01.00.00_dataset_name.xml'},
                               [{'collection_name': 'test_name',
                                 'fov': 0,
                                 'fov_filename': '2000-01-01_01.00.00_dataset_name_F00.ims',
                                 'round': 1},
                                {'collection_name': 'test_name',
                                 'fov': 1,
                                 'fov_filename': '2000-01-01_01.00.00_dataset_name_F01.ims',
                                 'round': 1}])]