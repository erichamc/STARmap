"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import json
import logging

import datajoint as dj
import h5py
import numpy as np
from datajoint import DataJointError

from starmap.common import (cell_segmentation, cloud_volume, ims_lib, io_lib, os_lib, registration)
from starmap.stitching import ims_stitch
from starmap.datajoint import dj_schema

SCHEMA = dj_schema.get('starmap', locals())

MAX_ROWS_TO_INSERT = 500


class PipelineError(Exception):
    pass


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


def get_tmp_dir():
    return (Environment() & {'parameter': 'worker_tmp_dir'}).fetch1('value')


def params_fetch(table, key):
    """Returns dictionary of param name-> value for a table, restricted by key.

    Parameters are considered those non-primary-key fields (a.k.a. secondary attributes)
    that are not timestamp fields ending in '_ts'
    """
    param_list = [a for a in table.heading.secondary_attributes if not a.endswith('_ts')]
    fetch = (table & key).fetch1(*param_list)
    if len(param_list) == 1:  # fetch1 returns value if one attribute requested, otherwise list
        fetch = [fetch]
    return dict(zip(param_list, fetch))


@SCHEMA
class Environment(dj.Lookup):
    """Table with parameters specific to the workflow environment."""
    definition = """
    parameter: varchar(32)
    ---
    value: varchar(256)
    """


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
class StitchingParams(dj.Manual):
    """Parameter sets for stitching together all FOVs for a round."""
    definition = """
    stitching_params_id: int auto_increment
    ---
    stitching_max_displacement_x: int
    stitching_max_displacement_y: int
    stitching_max_displacement_z: int

    stitching_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (stitching_max_displacement_x, stitching_max_displacement_y, stitching_max_displacement_z)
    """


@SCHEMA
class StitchedRound(dj.Computed):
    """An image stitched from all the FOVs in one round."""
    definition = """
    -> AcquisitionRound
    -> StitchingParams
    ---
    stitched_path: varchar(1024)  # Cloud Volume containing fully stiched aquisition round
    stitched_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        if len(ImageCollectionMetadata & key) == 0:
            logging.info('Skipping stitching until metadata extraction is complete')
            return

        dset_name, path, tmp_dir = dset_info('stitching', key)

        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        xml_filename = (AcquisitionRound & key).fetch1('round_terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')

        stitching_params = params_fetch(StitchingParams, key)

        files_needed = [xml_filename] + list(raw_filename_list)

        with io_lib.FileLevel(tmp_dir, files_needed) as flevel:
            xml_filename_local = flevel.filename_map[xml_filename]
            stitched_dir = ims_stitch.terastitch(xml_filename_local, dapi_channel, stitching_params)

            tiffs = os_lib.glob(os_lib.pathjoin(stitched_dir, '*', '*', '*', '*', '*.tif'))
            if not tiffs:
                raise RuntimeError('No output found from stitching')
            cloud_volume.create_from_dir(stitched_dir, voxel_size_zyx_nm, path, dset_name)

        key['stitched_path'] = path
        self.insert1(key)


@SCHEMA
class NucSegParams(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuc_seg_params_id: int auto_increment
    ---
    watershed_filter_size_nm: int
    watershed_smoothing_size_nm: int
    watershed_fill_radius_nm: int
    watershed_local_max_footprint_nm: int
    watershed_connectivity_nm: int

    nuc_seg_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (watershed_filter_size_nm, watershed_smoothing_size_nm, watershed_fill_radius_nm, watershed_local_max_footprint_nm, watershed_connectivity_nm)
    """


@SCHEMA
class NucSeg(dj.Computed):
    """Labelled image of detected nuclei."""
    definition = """
    -> StitchedRound.proj(nuc_seg_round='round')
    -> NucSegParams
    ---
    nuc_seg_path: varchar(1024)
    nuc_seg_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict to the subset requested by the Processing table.  Only segment base round."""
        # TODO: This should be the base round for registration!
        return super().key_source & Processing & {'nuc_seg_round': 0}

    def make(self, key):
        dset_name, path, _ = dset_info('nuc_seg', key)

        # TODO: Copy this over from Stitched Round
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')

        cloud_volume_path = (StitchedRound & key).fetch1('stitched_path')
        param_dct = params_fetch(NucSegParams, key)

        data_zyx = cloud_volume.read_channel_from_path(cloud_volume_path, dapi_channel)

        results = cell_segmentation.run(data_zyx, voxel_size_zyx_nm, param_dct)

        areas = cell_segmentation.randomize_labels(results['areas'])
        areas = areas.astype(np.uint32)  # Image comes back as int32, but cloud-volume needs uint32
        areas = np.expand_dims(areas, axis=0)  # Add channel dimension

        cloud_volume.create(areas, voxel_size_zyx_nm, path, dset_name)

        key['nuc_seg_path'] = path
        self.insert1(key)


@SCHEMA
class CellBodySegParams(dj.Manual):
    """Parameterization of algorithms used for cell body segmentation."""
    definition = """
    cellbody_seg_params_id: int auto_increment
    ---

    cellbody_seg_method: varchar(32)
    cellbody_seg_dilation_size_nm: int

    cellbody_seg_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (cellbody_seg_method, cellbody_seg_dilation_size_nm)
    """


@SCHEMA
class CellBodySeg(dj.Computed):
    """Labelled image of detected cell bodies."""
    definition = """
    -> NucSeg
    -> CellBodySegParams
    ---
    cellbody_seg_path: varchar(1024)
    cellbody_seg_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        dset_name, path, _ = dset_info('cellbody_seg', key)

        # TODO: Copy this over from Stitched Round
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        cloud_volume_path = (NucSeg & key).fetch1('nuc_seg_path')
        param_dct = params_fetch(CellBodySegParams, key)

        data_zyx = cloud_volume.read_channel_from_path(cloud_volume_path, 0)  # Only the 0th channel is present.

        result = cell_segmentation.cellbody_segmentation(data_zyx, voxel_size_zyx_nm, param_dct)

        # TODO: Add channel dimension within cloud_volume library.
        result = np.expand_dims(result, axis=0)  # Add channel dimension
        cloud_volume.create(result, voxel_size_zyx_nm, path, dset_name)

        key['cellbody_seg_path'] = path
        self.insert1(key)


@SCHEMA
class NucSegAnaParams(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuc_seg_ana_params_id: int auto_increment
    ---
    nuc_seg_ana_min_pixel_count: int

    nuc_seg_ana_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (nuc_seg_ana_min_pixel_count)
    """


@SCHEMA
class NucSegAna(dj.Computed):
    """Calculates the centroids of labelled areas in segmentation images."""
    definition = """
    -> NucSeg
    -> NucSegAnaParams
    """

    class NucSegDetails(dj.Part):
        """Coordinates of the segmented regions."""
        definition = """
        -> master
        segment_label: int
        ---
        centroid_z_px: float
        centroid_y_px: float
        centroid_x_px: float
        segment_num_pixels: float
        segment_signal_sum: float
        """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        round_restrict = {'round': key['nuc_seg_round']}

        dapi_query = ImageCollectionMetadata.RoundMetadata & key & round_restrict & {'channel_description': 'dapi'}
        dapi_channel = dapi_query.fetch1('channel')

        image_volume_path = (StitchedRound & key & round_restrict).fetch1('stitched_path')

        segmentation_path = (NucSeg & key).fetch1('nuc_seg_path')
        min_pixel_count = (NucSegAnaParams & key).fetch1('nuc_seg_ana_min_pixel_count')

        image = cloud_volume.read_channel_from_path(image_volume_path, dapi_channel)

        # Only one channel (channel==0) exists in a segmentation image.
        segmentation = cloud_volume.read_channel_from_path(segmentation_path, channel=0)

        segmentation_stats_df = cell_segmentation.calculate_stats(image, segmentation, min_pixel_count)
        # Add primary key values to the Dataframe, and set its index to match table index.
        for key_name, value in key.items():
            segmentation_stats_df[key_name] = value
        segmentation_stats_df.set_index(self.NucSegDetails.primary_key, inplace=True)

        self.insert1(key)

        # TODO: Tuck this into a library
        for index in range(0, segmentation_stats_df.shape[0], MAX_ROWS_TO_INSERT):
            df_chunk = segmentation_stats_df[index:index + MAX_ROWS_TO_INSERT]
            self.NucSegDetails().insert(df_chunk)


@SCHEMA
class RegistrationParams(dj.Manual):
    """Parameters governing how registration is performed."""
    definition = """
    registration_params_id: int auto_increment
    ---
    registration_method: varchar(32)
    registration_base_round: int
    registration_upsample_factor: int
    registration_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (registration_method, registration_base_round, registration_upsample_factor)
    """


@SCHEMA
class RegisteredRound(dj.Computed):
    """Images after registering to round 0."""
    definition = """
    -> StitchedRound
    -> RegistrationParams
    ---
    registration_shift_x = NULL: float
    registration_shift_y = NULL: float
    registration_shift_z = NULL: float
    registration_error = NULL: float
    registration_diffphase = NULL: float
    registered_round_path: varchar(1024)
    registered_round_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        dset_name, path, _ = dset_info('registration', key)

        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        logging.info('DAPI channel: %d', dapi_channel)

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        method, base_round, upsample_factor = (RegistrationParams & key).fetch1('registration_method',
                                                                                'registration_base_round',
                                                                                'registration_upsample_factor')
        if method != 'fft_translation':
            raise PipelineError('Unknown registration method: %s' % method)

        volume = (StitchedRound & key).fetch1('stitched_path')
        if key['round'] == base_round:
            key['registered_round_path'] = volume
            self.insert1(key)
            return

        base_key = {**key, 'round': base_round}
        try:
            base_volume = (StitchedRound & base_key).fetch1('stitched_path')
        except DataJointError as error:
            logging.info('Cannot register yet -- base round is not stitched.\n%s', error)
            return

        data = cloud_volume.read_from_path(volume)  # 4d, including channel dimension
        dapi_base_data = cloud_volume.read_channel_from_path(base_volume, dapi_channel)  # 3d: No channel dimension

        min_shape = list(map(min, zip(data.shape[1:], dapi_base_data.shape)))
        logging.info('Cropping data.shape=%s and base_data.shape=%s to %s', data.shape[1:], dapi_base_data.shape,
                     min_shape)

        data = np.resize(data, [data.shape[0]] + min_shape)  # Do not reshape in channel dimension
        dapi_base_data = np.resize(dapi_base_data, min_shape)

        reg_shift, error, diffphase, registered_data = registration.register_volume_to_dapi(
            dapi_base_data, data, dapi_channel, upsample_factor)
        cloud_volume.create(registered_data, voxel_size_zyx_nm, path, dset_name)

        key['registration_shift_z'] = reg_shift[0]
        key['registration_shift_y'] = reg_shift[1]
        key['registration_shift_x'] = reg_shift[2]
        key['registration_error'] = error[0]
        key['registration_diffphase'] = diffphase
        key['registered_round_path'] = path
        self.insert1(key)


@SCHEMA
class CellBodySegAnaParams(dj.Manual):
    """Parameters governing how cell body analysis is performed."""
    definition = """
    cellbody_seg_ana_params_id: int auto_increment
    ---
    cellbody_seg_ana_method: varchar(32)

    cellbody_seg_ana_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (cellbody_seg_ana_method)
    """


@SCHEMA
class CellBodySegAna(dj.Computed):
    """"""
    definition = """
    -> CellBodySeg
    -> RegisteredRound
    -> CellBodySegAnaParams
    ---
    cellbody_seg_ana_ts = CURRENT_TIMESTAMP : timestamp
    """

    class CellBodyDetails(dj.Part):
        """Pixels per cell body."""
        definition = """
        -> master
        segment_label: int
        channel: int
        ---
        cellbody_pixel_count: float
        cellbody_pixel_sum: float
        """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        cell_path = (CellBodySeg & key).fetch1('cellbody_seg_path')
        reg_path = (RegisteredRound & key).fetch1('registered_round_path')

        reg_vol = cloud_volume.read_from_path(reg_path)
        cell_vol = cloud_volume.read_channel_from_path(cell_path, 0)

        cellbody_stats_df = cell_segmentation.cellbody_seg_ana_count_sig_pixels(reg_vol, cell_vol, dapi_channel)

        self.insert1(key)

        # Add primary key values to the Dataframe, and set its index to match table index.
        for key_name, value in key.items():
            cellbody_stats_df[key_name] = value
        cellbody_stats_df.reset_index().set_index(self.CellBodyDetails.primary_key, inplace=True)

        for index in range(0, cellbody_stats_df.shape[0], MAX_ROWS_TO_INSERT):
            df_chunk = cellbody_stats_df[index:index + MAX_ROWS_TO_INSERT]
            self.CellBodyDetails.insert(df_chunk)


@SCHEMA
class CellBodySegAnaVizParams(dj.Manual):
    """Parameters governing how cell body analysis is performed."""
    definition = """
    cellbody_seg_ana_viz_params_id: int auto_increment
    ---
    cellbody_seg_ana_viz_method: varchar(32)

    cellbody_seg_ana_viz_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (cellbody_seg_ana_viz_method)
    """


@SCHEMA
class CellBodySegAnaViz(dj.Computed):
    """"""
    definition = """
    -> NucSeg
    -> CellBodySegAna
    -> CellBodySegAnaVizParams
    ---
    cellbody_seg_ana_viz_path: varchar(1024)
    cellbody_seg_ana_viz_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        dset_name, path, _ = dset_info('cellbody_seg_ana_viz', key)

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        method = (CellBodySegAnaVizParams & key).fetch1('cellbody_seg_ana_viz_method')

        query = CellBodySegAna.CellBodyDetails & key
        query = query & f'{method} > 0'
        stats_df = query.fetch(format='frame')

        levels_to_remove = list(set(stats_df.index.names) - {'segment_label', 'channel'})
        stats_df = stats_df.droplevel(levels_to_remove)
        series = stats_df[method]

        nuc_path = (NucSeg & key).fetch1('nuc_seg_path')
        nuc_labels = cloud_volume.read_channel_from_path(nuc_path, 0)

        cellbody_labels = cell_segmentation.cellbody_scale_labels(nuc_labels, series)

        cloud_volume.create(cellbody_labels, voxel_size_zyx_nm, path, dset_name)

        key['cellbody_seg_ana_viz_path'] = path
        self.insert1(key)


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
class Processing(dj.Manual):
    """Desired Pipeline Processing."""
    definition = """
    processing_id: int auto_increment
    ---
    -> ImageCollection
    -> StitchingParams
    -> NucSegParams
    -> NucSegAnaParams
    -> RegistrationParams
    -> CellBodySegParams
    -> CellBodySegAnaParams
    -> CellBodySegAnaVizParams

    processing_ts = CURRENT_TIMESTAMP : timestamp
    unique index (collection_name, stitching_params_id, nuc_seg_params_id, nuc_seg_ana_params_id, registration_params_id, cellbody_seg_params_id, cellbody_seg_ana_params_id, cellbody_seg_ana_viz_params_id)
    """


TABLES_TO_POPULATE = [
    # ImageCollectionMetadata,
    # StitchedRound,
    # RegisteredRound,
    # NucSeg,
    NucSegAna,
    # CellBodySeg,
    # CellBodySegAna,
    # CellBodySegAnaViz,
    # CloudVolumeFov,
]