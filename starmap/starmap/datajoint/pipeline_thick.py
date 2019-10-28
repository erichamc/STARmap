"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj

from starmap.common import cloud_volume
from starmap.common import io_lib
from starmap.stitching import ims_stitch

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,

CLOUD_VOLUME_DIR = 'cloud_volume'
def cloud_volume_path(output_dir, name, rnd, fov):
    """Standard path for cloud volumes."""
    base = f'{output_dir}/{CLOUD_VOLUME_DIR}/{name}/round{rnd:02}/'
    if isinstance(fov, str):
        return f'{base}fov{fov}'
    return f'{base}{fov:03}'


def cloud_volume_dataset_name(name, rnd, fov):
    """Standard dataset name for cloud volumes."""
    base = f'{name}-round{rnd:02}-'
    if isinstance(fov, str):
        return f'{base}{fov}'
    return f'{base}fov{fov:03}'


# TODO: Make these pipeline parameters.
PARAMS = {
    'worker_tmp_dir': '/work',
    'output_data_dir': 'gs://starmap-dev/data',
}


SCHEMA = dj.schema('dev_starmap', locals())

@SCHEMA
class ImageCollection(dj.Manual):
    """Collection of STARmap images, representing one entire dataset taken over several rounds."""
    definition = """
    collection_name: varchar(64)
    ---
    collection_description: varchar(1024)
    collection_complete: bool
    collection_ts = CURRENT_TIMESTAMP : timestamp
    """

@SCHEMA
class AcquisitionRound(dj.Manual):
    """A set of images representing all FOVs for one round of acquisition."""
    definition = """
    -> ImageCollection
    round: int
    ---
    round_done_filename: varchar(1024)
    terastitcher_xml_filename: varchar(1024)  # File containing FOV layout information
    round_ts = CURRENT_TIMESTAMP : timestamp
    """

    class Fov(dj.Part):
        """Image file representing one 4-d field of view: 3 spatial dims and 1 channel dim."""
        definition = """
        -> AcquisitionRound
        fov: int
        ---
        fov_filename: varchar(1024)  # File containing multi-channel image
        fov_ts = CURRENT_TIMESTAMP : timestamp
        """


@SCHEMA
class StitchedRound(dj.Computed):
    """An image stitched from all the FOVs in one round."""
    definition = """
    -> AcquisitionRound
    ---
    stitched_filename: varchar(1024)  # File containing fully stiched aquisition
    stitched_image_ts = CURRENT_TIMESTAMP : timestamp
    """
    def make(self, key):
        collection_name = (ImageCollection & key).fetch1('collection_name')
        xml_filename = (AcquisitionRound & key).fetch1('terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')
        with tempfile.TemporaryDirectory(prefix=__name__, dir=PARAMS['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', xml_filename] + list(raw_filename_list) + [temp_dir]
            subprocess.run(cmd, check=True)

            xml_filename_local = os.path.join(temp_dir, os.path.basename(xml_filename))
            stitched_local = ims_stitch.terastitch(xml_filename_local)

            logging.info('Copying stitched image: %s', stitched_local)
            stitched_basename = os.path.basename(stitched_local)
            stitched_remote = os.path.join(PARAMS['output_data_dir'], STITCHED_DIR, collection_name,
                                           stitched_basename)
            cmd = ['gsutil', '-m', 'cp', stitched_local, stitched_remote]
            subprocess.run(cmd, check=True)

        key['stitched_filename'] = stitched_remote
        self.insert1(key)


@SCHEMA
class CloudVolumeFov(dj.Computed):
    """Cloud Volume format of a single field of view."""
    definition = """
    -> AcquisitionRound.Fov
    ---
    cloud_volume_fov_path: varchar(1024)  # Path to cloud volume data
    cloud_volume_fov_ts = CURRENT_TIMESTAMP : timestamp
    """
    def make(self, key):
        name, rnd, fov, fname = (AcquisitionRound.Fov & key).fetch1(
            'collection_name', 'round', 'fov', 'fov_filename')

        with tempfile.TemporaryDirectory(prefix=__name__, dir=PARAMS['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
            subprocess.run(cmd, check=True)
            local_fname = os.path.join(temp_dir, os.path.basename(fname))
            raw_data, voxel_size_nm = io_lib.read_ims_and_dims(local_fname)

        path = cloud_volume_path(PARAMS['output_data_dir'], name, rnd, fov)
        dataset_name = cloud_volume_dataset_name(name, rnd, fov)
        cloud_volume.create(raw_data, voxel_size_nm, path, dataset_name)
        key['cloud_volume_fov_path'] = path
        self.insert1(key)


@SCHEMA
class CloudVolumeStitchedRound(dj.Computed):
    """Cloud Volume format of a single round."""
    definition = """
    -> StitchedRound
    ---
    cloud_volume_stitched_path: varchar(1024)  # Path to cloud volume data
    cloud_volume_stitched_ts = CURRENT_TIMESTAMP : timestamp
    """
    def make(self, key):
        name, rnd, fname = (StitchedRound & key).fetch1(
            'collection_name', 'round', 'stitched_filename')

        with tempfile.TemporaryDirectory(prefix=__name__, dir=PARAMS['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
            subprocess.run(cmd, check=True)
            local_fname = os.path.join(temp_dir, os.path.basename(fname))
            raw_data, voxel_size_nm = io_lib.read_ims_and_dims(local_fname)

        path = cloud_volume_path(PARAMS['output_data_dir'], name, rnd, 'stitched')
        dataset_name = cloud_volume_dataset_name(name, rnd, 'stitched')
        cloud_volume.create(raw_data, voxel_size_nm, path, dataset_name)
        key['cloud_volume_stitched_path'] = path
        self.insert1(key)
