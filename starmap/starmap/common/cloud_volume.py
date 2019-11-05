"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer."""
import logging
import time

import cloudvolume
import numpy as np
import tinybrain

DEFAULT_OFFSET_ZYX = (0, 0, 0)
DEFAULT_CHUNK_SIZE_ZYX = (32, 256, 256)
MAX_MIP_DIM = 512
COMPRESS = None  # Default is gzip.  Set False for no compression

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
    logging.info('Transposing data')
    raw_data = np.transpose(raw_data_czyx)
    voxel_size_nm = np.flip(voxel_size_zyx_nm).astype(np.int)
    offset = np.flip(offset_zyx)
    chunk_size = np.flip(chunk_size_zyx)

    logging.info('Storing cloud-volume with x, y, z, c shape: %s', raw_data.shape)
    logging.info('Storing cloud-volume with x, y, z voxel sizes (nm): %s', voxel_size_nm)
    logging.info('Storing cloud-volume with x, y, z offset: %s', offset)
    logging.info('Storing cloud-volume with x, y, z chunk size: %s', chunk_size)

    max_mip_scale_factor = np.max(raw_data.shape[:3]) / MAX_MIP_DIM
    max_mip = np.log2(max_mip_scale_factor)
    max_mip = np.ceil(max_mip).astype(np.int)

    info = cloudvolume.CloudVolume.create_new_info(
        num_channels=raw_data.shape[3],
        layer_type='image',
        data_type=raw_data.dtype.name,
        encoding='raw', # raw, jpeg, compressed_segmentation, fpzip, kempressed
        resolution=voxel_size_nm,  # nanometers
        voxel_offset=offset,
        chunk_size=chunk_size,
        volume_size=raw_data.shape[:3],
        max_mip=max_mip,
    )
    info['quantiles'] = quantiles.tolist()

    if output_dir.startswith('/'):
        output_dir = f'file://{output_dir}'

    vol = cloudvolume.CloudVolume(output_dir, info=info, compress=COMPRESS, progress=False,
                                  parallel=True)
    # pylint: disable=no-member
    vol.commit_info()
    vol.provenance.processing.append({
        'dataset_name': dataset_name,
        'method': 'starmap.common.cloud_volume.create',
        'date': time.strftime('%Y-%m-%d %H:%M:%s %Z')
    })
    vol.commit_provenance()
    logging.info('Storing original resolution: %s', raw_data.shape)
    vol[()] = raw_data  # pylint: disable=unsupported-assignment-operation

    if max_mip:
        logging.info('Downsampling %d times', max_mip)
        downsamples = tinybrain.downsample_with_averaging(raw_data, (2, 2, 1, 1), num_mips=max_mip)
        for mip, downsample in enumerate(downsamples):
            vol = cloudvolume.CloudVolume(output_dir, mip=mip+1, compress=COMPRESS, progress=False,
                                        parallel=True)
            logging.info('Storing downsampled resolution: %s', downsample.shape)
            vol[()] = downsample  # pylint: disable=unsupported-assignment-operation

    return vol
