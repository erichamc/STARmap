# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj

from starmap.stitching import ims_stitch

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,

schema = dj.schema('dev_starmap', locals())

@schema
class ImageCollection(dj.Manual):
    definition = """
    collection_name: varchar(64)
    ---
    collection_description: varchar(1024)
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
class ParameterGroup(dj.Manual):
    definition = """
    param_group_id: int auto_increment
    ---
    param_group_name: varchar(64) unique
    param_group_ts = CURRENT_TIMESTAMP : timestamp
    """

    @schema
    class Parameters(dj.Part):
        definition = """
        -> master
        name: varchar(64)
        ---
        worker_tmp_dir: varchar(1024)
        output_data_dir: varchar(1024)
        """


@schema
class AcquisitionRoundProcessing(dj.Manual):
    definition = """
    acq_round_processing_id: int auto_increment
    ---
    -> ImageCollection
    -> ParameterGroup
    """    
    

@schema
class StitchedImage(dj.Computed):
    definition = """
    -> AcquisitionRoundProcessing
    ---
    stitched_filename: varchar(1024)  # File containing fully stiched aquisition
    """
    def make(self, key):
        collection_name = (ImageCollection & key).fetch1('collection_name')
        xml_filename = (AcquisitionRound & key).fetch1('terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('raw_filename')
        
        params = (ParameterGroup.Parameters & key).fetch1(as_dict=True)

        with tempfile.TemporaryDirectory(prefix=__name__, dir=params['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', xml_filename] + list(raw_filename_list) + [temp_dir]
            subprocess.run(cmd, check=True)

            xml_filename_local = os.path.join(temp_dir, os.path.basename(xml_filename))
            stitched_local = ims_stitch.terastitch(xml_filename_local)

            logging.info(f'Copying stitched image: {stitched_local}')
            stitched_basename = os.path.basename(stitched_local)
            stitched_remote = os.path.join(params['output_data_dir'], STITCHED_DIR, collection_name, stitched_basename)
            cmd = ['gsutil', '-m', 'cp', stitched_local, stitched_remote]
            subprocess.run(cmd, check=True)

        key['stitched_filename'] = stitched_remote
        self.insert1(key)

