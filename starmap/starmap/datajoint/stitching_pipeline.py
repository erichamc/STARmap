# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj

from starmap.stitching import ims_stitch

schema = dj.schema('dev_stitching', locals())

@schema
class ImageCollection(dj.Manual):
    definition = """
    # Rounds of Processing
    collection_id: int auto_increment
    ---
    collection_name: varchar(256) unique
    image_collection_ts = CURRENT_TIMESTAMP : timestamp
    """

@schema
class AcquisitionRound(dj.Manual):
    definition = """
    -> ImageCollection
    round: int
    ---
    done_filename: varchar(1024) unique
    terastitcher_xml_filename: varchar(1024) unique  # File containing FOV layout information
    round_ts = CURRENT_TIMESTAMP : timestamp
    """

    class Fov(dj.Part):
        definition = """
        -> AcquisitionRound
        fov: int
        ---
        raw_filename: varchar(1024) unique  # File containing multi-channel image
        fov_ts = CURRENT_TIMESTAMP : timestamp
        """


@schema
class StitchedImage(dj.Computed):
    definition = """
    -> AcquisitionRound
    ---
    stitched_filename: varchar(1024)  # File containing fully stiched aquisition
    """
    def make(self, key):
        xml_filename = (AcquisitionRound & key).fetch1('terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('raw_filename')
        raw_filename_list = list(raw_filename_list)
        collection_name = (ImageCollection & key).fetch1('collection_name')

        temp_base = '/mnt/ssd/tmp/'
        remote = f'/mnt/ssd/data/stitched/{collection_name}'
        # remote = 'gs://starmap-dev'

        with tempfile.TemporaryDirectory(prefix=__name__, dir=temp_base) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', xml_filename] + raw_filename_list + [temp_dir]
            subprocess.run(cmd, check=True)

            xml_filename_local = os.path.join(temp_dir, os.path.basename(xml_filename))
            stitched_local = ims_stitch.terastitch(xml_filename_local)

            logging.info(f'Copying stitched image: {stitched_local}')
            stitched_basename = os.path.basename(stitched_local)
            stitched_remote = os.path.join(remote, stitched_basename)
            cmd = ['gsutil', '-m', 'cp', stitched_local, stitched_remote]
            subprocess.run(cmd, check=True)

        key['stitched_filename'] = stitched_remote
        self.insert1(key)

