"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer."""

import logging
import os
import secrets
import subprocess
import tempfile
import time

import cloudvolume
import numpy as np

from starmap.common import io_lib


CLOUD_VOLUME_DIR = 'cloud_volume'
CHUNK_SIZE = (128, 128, 16)

def convert_ims(ims_filename, output_data_dir, worker_tmp_dir, offset=(0, 0, 0)):
    """Convert an existing IMS file into Cloud-Volume format."""


    with tempfile.TemporaryDirectory(prefix=__name__, dir=worker_tmp_dir) as temp_dir:
        logging.info('Copying data to local directory: %s', temp_dir)
        cmd = ['gsutil', '-m', 'cp', ims_filename, temp_dir]
        subprocess.run(cmd, check=True)
        ims_filename_local = os.path.join(temp_dir, os.path.basename(ims_filename))
        raw_data, voxel_size_nm = io_lib.read_ims_and_dims(ims_filename_local)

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
        chunk_size=CHUNK_SIZE,
        volume_size=raw_data.shape[:3],
    )

    #random_hex = secrets.token_hex(16)
    scrambled_output_dir = f'{output_data_dir}/{CLOUD_VOLUME_DIR}'

    vol = cloudvolume.CloudVolume(scrambled_output_dir, info=info, progress=False)
    vol.commit_info()
    vol.provenance.processing.append({
        'method': 'starmap',
        'date': time.strftime('%Y-%m-%d %H:%M %Z')
    })
    vol.commit_provenance()
    vol[()] = raw_data

    return scrambled_output_dir
