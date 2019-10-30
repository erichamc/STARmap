"""Tests for cloud_volume.py module."""
import json
import os

import numpy as np
import pyfakefs  # pylint: disable=unused-import

from starmap.common import cloud_volume


def test_cloud_volume(fs):  # pylint: disable=invalid-name
    """Simple test to verify basic functionality."""
    output_dir = '/output'
    fs.create_dir(output_dir)
    raw_data = np.zeros((2, 3, 4, 4))
    voxel_size_nm = np.array([1000, 500, 500], dtype=np.int)
    cloud_volume.create(raw_data, voxel_size_nm,
                        'precomputed://file:///output_dir/test_cloud_volume',
                        'test_cloud_volume')
    assert 'info' in os.listdir('/output_dir/test_cloud_volume')
    with open('/output_dir/test_cloud_volume/info') as info_file:
        info = json.load(info_file)
    quantiles = info['quantiles']
    quantiles = np.array(quantiles)
    assert (21, 2) == quantiles.shape
