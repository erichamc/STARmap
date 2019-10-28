"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer."""
import time

import cloudvolume
import numpy as np

DEFAULT_OFFSET = (0, 0, 0)
DEFAULT_CHUNK_SIZE = (128, 128, 16)

def create(raw_data, voxel_size_nm, output_dir, dataset_name, offset=DEFAULT_OFFSET,
           chunk_size=DEFAULT_CHUNK_SIZE):
    """Convert an existing IMS file into Cloud-Volume format."""
    # Starmap io_lib returns c, z, y, z
    # Cloud volume expects x, y, z, c
    raw_data = np.flip(raw_data)
    voxel_size_nm = np.flip(voxel_size_nm)

    info = cloudvolume.CloudVolume.create_new_info(
        num_channels=raw_data.shape[3],
        layer_type='image',
        data_type=raw_data.dtype.name,
        encoding='raw', # raw, jpeg, compressed_segmentation, fpzip, kempressed
        resolution=voxel_size_nm,  # nanometers
        voxel_offset=offset,
        chunk_size=chunk_size,
        volume_size=raw_data.shape[:3],
    )

    vol = cloudvolume.CloudVolume(output_dir, info=info, progress=False)
    # pylint: disable=no-member
    vol.commit_info()
    vol.provenance.processing.append({
        'dataset_name': dataset_name,
        'method': 'starmap.common.cloud_volume.convert_ims',
        'date': time.strftime('%Y-%m-%d %H:%M %Z')
    })
    vol.commit_provenance()
    vol[()] = raw_data  # pylint: disable=unsupported-assignment-operation
