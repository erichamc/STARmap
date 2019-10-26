import numpy as np
import pyfakefs

from starmap.common import cloud_volume


def test_cloud_volume(fs):
    """Simple test to verify basic functionality."""
    output_dir = '/output_dir'
    fs.create_directory(output_dir)
    raw_data = np.zeros((2, 3, 4, 5, 5))
    voxel_size_nm = np.array([1000, 500, 500], dtype=np.int)
    dataset_name = 'test_cloud_volume'
    assert os.listdir('/output_dir/') == ['info']
