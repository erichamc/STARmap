# TODO: Add timestamps to all tables
# ts = CURRENT_TIMESTAMP : timestamp
# pylint: disable=no-member  # Datajoint does not play well with linting
import datajoint as dj

import sys
sys.path.append('../..')
from common import featurization
from common import io_lib
from common import processing
from common import registration

# TODO: Parameterize
schema = dj.schema('dev_db', locals())
dj.config['external'] = {
    'protocol': 'file',
    'location': '/Users/chrisroat/datajoint-external',
}

@schema
class MicroscopeSetup(dj.Manual):
    definition = """
    microscope_setup_id: int
    ---
    microscope_setup_name: varchar(256)
    """
    class Psf(dj.Part):
        definition = """
        -> master
        channel_id: int
        ---
        psf_filename: varchar(1024)
        """

@schema
class ImageCollection(dj.Manual):
    definition = """
    # Rounds of Processing
    collection_id: int
    ---
    collection_name: varchar(256)
    """

    class Fov(dj.Part):
        definition = """
        -> master
        fov_num: int
        ---
        """

    class Round(dj.Part):
        definition = """
        -> master.Fov
        round: int
        ---
        raw_filename: varchar(1024)  # File containing multi-channel image
        """

@schema
class DeconvolvedData(dj.Computed):
    definition = """
    # Deconvolve each channel on a separate worker.
    -> MicroscopeSetup
    -> ImageCollection.Fov
    ---
    deconvolved_data: external
    """
    def make(self, key):
        raw_filename_list = (ImageCollection.Round & key).fetch('raw_filename', order_by='round')
        psf_filename_list = (MicroscopeSetup.Psf & key).fetch('psf_filename', order_by='channel_id')
        raw_data = io_lib.read_raw_ims(raw_filename_list)
        psfs = io_lib.read_psfs(psf_filename_list)
        data = processing.deconvolve(raw_data, psfs, 30)  # TODO: Parameterize
        key['deconvolved_data'] = data
        self.insert1(key)

@schema
class RegisteredImages(dj.Computed):
    definition = """
    -> DeconvolvedData
    ---
    within_channel_shifts: longblob
    across_channel_shifts: longblob
    registered_data: external
    """
    def make(self, key):
        data = (DeconvolvedData & key).fetch1('deconvolved_data')
        df_chn, df_rnd, data_reg = registration.register(data, 1)  # TODO: Parameterize
        key['within_channel_shifts'] = df_chn.to_records().tostring()
        key['across_channel_shifts'] = df_rnd.to_records().tostring()
        key['registered_data'] = data_reg
        self.insert1(key)

@schema
class Features(dj.Computed):
    definition = """
    -> RegisteredImages
    ---
    features: longblob
    """
    def make(self, key):
        data_reg = (RegisteredImages & key).fetch1('registered_data')

        # TODO: Parameterize
        barcode_filename = '/Users/chrisroat/data/barcodes/picky_ofc_merged204_5base_barcodes.csv'
        gene_to_barcode = io_lib.read_barcode_file(barcode_filename)
        chn_to_dibase = {
            0: ['CT', 'AG', 'TC', 'GA'],
            1: ['GT', 'TG', 'AC', 'CA'],
            2: ['AT', 'CG', 'GC', 'TA'],
            3: ['TT', 'GG', 'CC', 'AA'],
        }

        df_final = featurization.featurize(data_reg, gene_to_barcode, chn_to_dibase)
        key['features'] = df_final.to_records().tostring()
        self.insert1(key)
