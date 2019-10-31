"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer."""
import logging
import time

import cloudvolume
import numpy as np

DEFAULT_OFFSET_ZYX = (0, 0, 0)
DEFAULT_CHUNK_SIZE_ZYX = (16, 128, 128)

def create(raw_data_czyx, voxel_size_zyx_nm, output_dir, dataset_name,
           offset_zyx=DEFAULT_OFFSET_ZYX, chunk_size_zyx=DEFAULT_CHUNK_SIZE_ZYX):
    """Convert a 4-d (c, z, y, x) array into Cloud-Volume format."""
    if len(raw_data_czyx.shape) != 4:
        raise ValueError('Expected shape 4-d cloud volume data, got: %s' % (raw_data_czyx.shape,))
    if len(voxel_size_zyx_nm) != 3:
        raise ValueError('Expected 3-d voxel sizes, got: %s' % voxel_size_zyx_nm)

    # Quantiles every 0.05 for each color channel.  It is more efficient to do this
    # before swapping axes order.
    quantiles = np.quantile(raw_data_czyx, np.linspace(0, 1, 21), axis=[1, 2, 3])

    # Swap axes.  Cloud volume expects x, y, z, c
    raw_data = np.transpose(raw_data_czyx)
    voxel_size_nm = np.flip(voxel_size_zyx_nm)
    offset = np.flip(offset_zyx)
    chunk_size = np.flip(chunk_size_zyx)

    logging.info('Storing cloud-volume with x, y, z, c shape: %s', raw_data.shape)
    logging.info('Storing cloud-volume with x, y, z voxel sizes (nm): %s', voxel_size_nm)
    logging.info('Storing cloud-volume with x, y, z offset: %s', offset)
    logging.info('Storing cloud-volume with x, y, z chunk size: %s', chunk_size)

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
    info['quantiles'] = quantiles.tolist()

    if output_dir.startswith('/'):
        output_dir = f'file://{output_dir}'
    vol = cloudvolume.CloudVolume(output_dir, info=info, progress=False)
    # pylint: disable=no-member
    vol.commit_info()
    vol.provenance.processing.append({
        'dataset_name': dataset_name,
        'method': 'starmap.common.cloud_volume.create',
        'date': time.strftime('%Y-%m-%d %H:%M %Z')
    })
    vol.commit_provenance()
    vol[()] = raw_data  # pylint: disable=unsupported-assignment-operation
    return vol
