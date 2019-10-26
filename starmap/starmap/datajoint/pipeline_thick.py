"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj

from starmap.common import cloud_volume
from starmap.stitching import ims_stitch

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,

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
        output_dir = '%s/%s/%s/%s' % (PARAMS['output_data_dir'], name, rnd, fov)
        path = cloud_volume.convert_ims(fname, output_dir, PARAMS['worker_tmp_dir'])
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
        output_dir = '%s/%s/stitched/%s' % (PARAMS['output_data_dir'], name, rnd)
        path = cloud_volume.convert_ims(fname, output_dir, PARAMS['worker_tmp_dir'])
        key['cloud_volume_stitched_path'] = path
        self.insert1(key)