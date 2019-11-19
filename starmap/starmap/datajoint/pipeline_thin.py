"""Processing pipeline for STARmap thin-section data processing."""

import json
import logging
import os

# pylint: disable=no-member  # Datajoint does not play well with linting
import datajoint as dj
import h5py
import numpy as np

from starmap.common import cloud_volume, featurization, ims_lib, io_lib, os_lib, registration

import dj_schema

SCHEMA = dj_schema.get('thick', locals())

MAX_ROWS_TO_INSERT = 500


class ThinSectionPipelineError(Exception):
    pass


def get_tmp_dir():
    return (Environment() & {'parameter': 'worker_tmp_dir'}).fetch1('value')


def dset_info(stage_name, key):
    df_env = Environment().fetch(format='frame')
    env = df_env.to_dict()['value']

    processing_id = (Processing & key).fetch1('processing_id')
    proc_name = f'proc{processing_id}'

    dct = {**env, **key, 'stage_name': stage_name, 'proc_name': proc_name}

    dataset_tmpl = '{collection_name}-{stage_name}-{proc_name}'
    if 'round' in dct:
        dataset_tmpl += '-round{round}'
    if 'fov' in dct:
        dataset_tmpl += '-fov{fov}'
    dataset_name = dataset_tmpl.format_map(dct)

    output_path = os_lib.pathjoin(dct['output_data_dir'], dct['collection_name'], dct['stage_name'], proc_name,
                                  dataset_name)

    tmp_dir = env['worker_tmp_dir']

    return dataset_name, output_path, tmp_dir


@SCHEMA
class Environment(dj.Lookup):
    """Table with parameters specific to the workflow environment."""
    definition = """
    parameter: varchar(32)
    ---
    value: varchar(256)
    """


@SCHEMA
class MicroscopeSetup(dj.Manual):
    definition = """
    microscope_setup_name: varchar(64)
    """

    class Psf(dj.Part):
        definition = """
        -> master
        psf_channel: int
        ---
        psf_filename: varchar(1024)
        """


@SCHEMA
class ImageCollection(dj.Manual):
    definition = """
    # Rounds of Processing
    collection_name: varchar(64)
    ---
    collection_description: varchar(256)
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
    round_acquisition_ts: timestamp
    round_done_filename: varchar(1024)
    round_terastitcher_xml_filename: varchar(1024)  # File containing FOV layout information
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
class ImageCollectionMetadata(dj.Computed):
    """Global information about collection of images."""
    definition = """
    -> ImageCollection
    ---
    voxel_size_z_nm: int
    voxel_size_y_nm: int
    voxel_size_x_nm: int

    collection_metadata_ts = CURRENT_TIMESTAMP : timestamp
    """

    class RoundMetadata(dj.Part):
        """Metadata for all data taken in a single acquisition round."""
        definition = """
        -> AcquisitionRound
        channel: int
        ---
        channel_description: varchar(128)
        channel_metadata: blob
        """

    class FovMetadata(dj.Part):
        """Metadata for a single field of view."""
        definition = """
        -> AcquisitionRound.Fov
        ---
        fov_metadata: blob
    """

    def make(self, key):
        # TODO: Move into key_source
        collection_complete = (ImageCollection & key).fetch1('collection_complete')
        if not collection_complete:
            return

        tmp_dir = get_tmp_dir()

        fovs = (AcquisitionRound.Fov & key).fetch('round', 'fov', 'fov_filename', as_dict=True)
        fov_filenames = [f['fov_filename'] for f in fovs]

        with io_lib.FileLevel(tmp_dir, fov_filenames) as flevel:
            for fov_dct in fovs:
                rnd = fov_dct['round']
                fov = fov_dct['fov']
                fov_filename = fov_dct['fov_filename']
                filename = flevel.filename_map[fov_filename]

                with h5py.File(filename, 'r') as h5_file:
                    metadata = ims_lib.get_metadata(h5_file)

                fov_key = dict(key, round=rnd, fov=fov, fov_metadata=json.dumps(metadata))
                self.FovMetadata().insert1(fov_key)

                info_md = metadata['DataSetInfo']
                if fov == 0:
                    num_channels = info_md['CustomData']['NumberOfChannels']
                    for chn in range(num_channels):
                        chn_md = info_md[f'Channel {chn}']
                        channel_description = 'dapi' if chn == num_channels - 1 else 'unknown'  # TODO: Get this from a file
                        chn_key = dict(key,
                                       round=rnd,
                                       channel=chn,
                                       channel_description=channel_description,
                                       channel_metadata=json.dumps(chn_md))
                        self.RoundMetadata().insert1(chn_key)
                    if rnd == 0:
                        img_md = info_md['Image']
                        voxel_size_nm = np.zeros(3, np.float64)
                        for dim_index, dim_name in enumerate(['X', 'Y', 'Z']):
                            extent = img_md['ExtMax%d' % dim_index] - img_md['ExtMin%d' % dim_index]
                            pixels = img_md[dim_name]
                            voxel_size_nm[dim_index] = 1000 * extent / pixels

                        coll_key = dict(key,
                                        voxel_size_x_nm=voxel_size_nm[0],
                                        voxel_size_y_nm=voxel_size_nm[1],
                                        voxel_size_z_nm=voxel_size_nm[2])
                        self.insert1(coll_key)


@SCHEMA
class CloudVolumeFov(dj.Computed):
    """Cloud Volume format of a single field of view."""
    definition = """
    -> AcquisitionRound.Fov
    ---
    fov_path: varchar(1024)  # Path to cloud volume data
    fov_path_ts = CURRENT_TIMESTAMP : timestamp
    """

    def make(self, key):
        # TODO: Move this into key source.
        if len(ImageCollectionMetadata & key) == 0:
            return

        # TODO: Harmonize non-processing based stages with processing based stages.
        stage_name = 'cloud_fov'

        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        dct = {**env, **key, 'stage_name': stage_name}

        dataset_tmpl = '{collection_name}-{stage_name}'
        if 'round' in dct:
            dataset_tmpl += '-round{round}'
        if 'fov' in dct:
            dataset_tmpl += '-fov{fov}'
        dset_name = dataset_tmpl.format_map(dct)

        path = os_lib.pathjoin(dct['output_data_dir'], dct['collection_name'], dct['stage_name'], dset_name)

        tmp_dir = env['worker_tmp_dir']

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')

        fname = (AcquisitionRound.Fov & key).fetch1('fov_filename')

        with io_lib.FileLevel(tmp_dir, [fname]) as flevel:
            local_fname = flevel.filename_map[fname]
            data_czyx = io_lib.read_ims(local_fname)

        cloud_volume.create(data_czyx, voxel_size_zyx_nm, path, dset_name)
        key['fov_path'] = path
        self.insert1(key)


@SCHEMA
class DeconvolvedFovParams(dj.Manual):
    """Parameter sets for deconvolving data."""
    definition = """
    deconvolved_params_id: int auto_increment
    ---
    deconvolved_method: varchar(32)

    deconvolved_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (deconvolved_method)
    """


@SCHEMA
class DeconvolvedFov(dj.Computed):
    definition = """
    # Deconvolve each channel on a separate worker.
    -> MicroscopeSetup
    -> CloudVolumeFov
    -> DeconvolvedFovParams
    ---
    deconvolved_fov_path: varchar(1024)
    deconvolved_fov_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        method = (DeconvolvedFovParams & key).fetch1('deconvolved_method')
        if method == 'no_deconvolution':
            fov_path = (CloudVolumeFov & key).fetch1('fov_path')
            key['deconvolved_fov_path'] = fov_path
        else:
            raise ThinSectionPipelineError('Do not recognize deconvolution method: %s' % method)
        # else:
        #     raw_filename_list = (ImageCollection.Round & key).fetch('raw_filename', order_by='round')
        #     psf_filename_list = (MicroscopeSetup.Psf & key).fetch('psf_filename', order_by='channel_id')
        #     raw_data = io_lib.read_raw_ims(raw_filename_list)
        #     psfs = io_lib.read_psfs(psf_filename_list)
        #     data = processing.deconvolve(raw_data, psfs, 30)  # TODO: Parameterize
        #     key['deconvolved_data'] = data
        self.insert1(key)


# This next one is super tricky.  It does not use the typical DataJoint construction, and so is brittle.  Be very
# careful in updating dependencies or the key source.
# The reason for the non-standard setup is because the grouping is changed from by-round to by-fov.  The direct
# dependency is only on DeconvolvedFov, but is setup to group by fov.  To accomplish this:
#   1. The dependencies in the `definition` are setup to be those dependencies of DeconvolvedFov, except for 'round'.
#      Tables are used where possible, so any changes to those tables are immediately picked up here.  The use of
#      `ImageCollection` and `fov` is the magic to group the rounds together by fov.
#   2. The `key_source` is updated to only look for a single round from `DeconvolvedFov`, so only one round per fov is
#      processed.
#   3. In `make`, there is a check done to determine if all rounds have been deconvolved for the given fov.  If all
#      rounds are deconvolved, all the data is downloaded and the full registration begins.


# TODO: Move longblobs to Part tablesd.
@SCHEMA
class RegisteredFovStack(dj.Computed):
    definition = """
    -> MicroscopeSetup
    -> DeconvolvedFovParams
    -> ImageCollection
    fov: int
    ---
    registered_within_channel_shifts: longblob
    registered_across_channel_shifts: longblob

    registered_ts = CURRENT_TIMESTAMP : timestamp
    """

    class RegisteredFovRound(dj.Part):
        definition = """
        -> master
        round: int
        ---
        registered_path: varchar(1024)
        """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return DeconvolvedFov & {'round': 0}

    def make(self, key):
        num_rounds = len(AcquisitionRound & {'collection_name': key['collection_name']})

        round_key = {k: v for k, v in key.items() if k != 'round'}
        deconvolved_paths = (DeconvolvedFov & round_key).fetch('deconvolved_path', order_by='round')

        if len(deconvolved_paths) != num_rounds:
            logging.info('Waiting for all rounds to be processed for %s', key)
            return

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        deconvolved_data = cloud_volume.read_multiround_data(deconvolved_paths)
        df_chn, df_rnd, data_reg = registration.register(deconvolved_data, 0)  # TODO: Parameterize

        key['registered_within_channel_shifts'] = df_chn.to_records().tostring()
        key['registered_across_channel_shifts'] = df_rnd.to_records().tostring()
        self.insert1(key)

        # TODO: Tuck this into cloud-volume
        for rnd in range(num_rounds):
            registered_key = {**key, 'round': rnd}
            dset_name, path, _ = dset_info('registered_fov', registered_key)
            cloud_volume.create(data_reg[rnd], voxel_size_zyx_nm, path, dset_name)
            rnd_key = {**key, 'registered_path': path}
            self.RegisteredFovRound.insert1(rnd_key)


@SCHEMA
class FovStackFeatures(dj.Computed):
    definition = """
    -> RegisteredFovStack
    """

    class FovStackDetails(dj.Part):
        definition = """
        -> master
        feature: int
        chns: varchar(32)
        gene: varchar(256)
        """

    def make(self, key):
        registered_paths = (RegisteredFovStack & key).fetch('registered_path', order_by='round')

        data_reg = cloud_volume.read_multi_round_data(registered_paths)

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

        self.insert1(key)

        for index in range(0, df_final.shape[0], MAX_ROWS_TO_INSERT):
            df_chunk = df_final[index:index + MAX_ROWS_TO_INSERT]
            self.FovStackDetails.insert(df_chunk)


@SCHEMA
class Processing(dj.Manual):
    """Desired Pipeline Processing."""
    definition = """
    processing_id: int auto_increment
    ---
    -> ImageCollection
    -> DeconvolvedFovParams

    processing_ts = CURRENT_TIMESTAMP : timestamp
    unique index (collection_name, deconvolved_params_id)
    """


TABLES_TO_POPULATE = [
    ImageCollectionMetadata,
    CloudVolumeFov,
    DeconvolvedFov,
    RegisteredFovStack,
    FovStackFeatures,
]
