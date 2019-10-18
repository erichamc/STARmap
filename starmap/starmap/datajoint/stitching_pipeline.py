# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj

from starmap.stitching import flip_xml

logger = logging.getLogger(__name__)

dj.config['database.user'] = 'roat'
dj.config['database.password'] = 'i2likeit'

schema = dj.schema('dev_stitching', locals())

@schema
class ImageCollection(dj.Manual):
    definition = """
    # Rounds of Processing
    collection_id: int auto_increment
    ---
    collection_name: varchar(256)
    image_collection_ts = CURRENT_TIMESTAMP : timestamp
    """

@schema
class AcquisitionRound(dj.Manual):
    definition = """
    -> ImageCollection
    round: int
    ---
    done_filename: varchar(1024)
    terastitcher_xml_filename: varchar(1024)  # File containing FOV layout information
    round_ts = CURRENT_TIMESTAMP : timestamp
    """

    class Fov(dj.Part):
        definition = """
        -> AcquisitionRound
        fov: int
        ---
        raw_filename: varchar(1024)  # File containing multi-channel image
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
        collection_name = (ImageCollection & key).fetch1('collection_name')

        raw_filenames_cmd = ' '.join(f'"{f}"' for f in raw_filename_list)

        # TODO: Make this a function
        with tempfile.TemporaryDirectory(prefix=__name__, dir='/mnt/ssd/tmp') as tempdir:
            # Copies in the XML and IMS files
            cmd = f'gsutil -m cp "{xml_filename}" {raw_filenames_cmd} "{tempdir}"'
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            result.check_returncode()

            # Corrects errors in the XML file
            xml_filename_local = os.path.join(tempdir, os.path.basename(xml_filename))
            xml_flip_filename = append_flip(xml_filename_local)
            flip_xml.flip_file(xml_filename_local, xml_flip_filename)

            # Perform the stitching
            dir_path = os.path.dirname(os.path.realpath(__file__))
            stitch_bin = os.path.join(dir_path, '..', 'stitching', 'stitch.sh')
            cmd = f'{stitch_bin} /usr/local/bin/ {xml_flip_filename}'
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True, 
                                    universal_newlines=True)
            result.check_returncode()
            stitched_local = result.stdout.splitlines()[-1]

            # Copy Stitched file to the destination.
            stitched_basename = os.path.basename(stitched_local)
            remote = 'gs://starmap-dev'  # TODO: Needs to be a parameter
            stitched_remote = f'{remote}/data/stitched/{collection_name}/{stitched_basename}'
            cmd = f'gsutil -m cp {stitched_local} {stitched_remote}'
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            result.check_returncode()

        key['stitched_filename'] = stitched_remote
        self.insert1(key)

def append_flip(filename):
    return "{0}_{2}{1}".format(*os.path.splitext(filename) + ('flip',))