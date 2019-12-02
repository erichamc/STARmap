"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import json
import logging

import datajoint as dj
import h5py
import numpy as np
from datajoint import DataJointError

from starmap.common import nuclei_detection
from starmap.common import nuclei_segmentation
from starmap.common import (cell_segmentation, cell_body_segmentation, cloud_volume, ims_lib, io_lib, os_lib,
                            registration, stitching)
from starmap.datajoint import dj_schema

SCHEMA = dj_schema.get('starmap', locals())

MAX_ROWS_TO_INSERT = 500


class ThickPipelineError(Exception):
    """Error occurred during thick section pipeline."""


def chunked_write(table, key, dframe):
    """Write large dataframe to db table in chunks.  Without chunking, timeouts occur."""

    # Add primary key values to the Dataframe, and set its index to match table index.
    for key_name, value in key.items():
        dframe[key_name] = value
    dframe.set_index(table.primary_key, inplace=True)

    for index in range(0, dframe.shape[0], MAX_ROWS_TO_INSERT):
        df_chunk = dframe[index:index + MAX_ROWS_TO_INSERT]
        table.insert(df_chunk)


def dset_info(stage_name, key):
    """Return a (name, path) tuple indicating the unique name and cloudpath for a processing stage."""
    output_data_dir = (Environment() & {'parameter': 'output_data_dir'}).fetch1('value')
    collection_name = key['collection_name']

    dataset_name = '%s-%s' % (collection_name, stage_name)
    output_path = os_lib.pathjoin(output_data_dir, collection_name, stage_name)

    try:
        processing_id = ((Processing * ProcessingParams) & key).fetch1('processing_id')
        proc_name = f'proc{processing_id}'
        dataset_name += f'-{proc_name}'
        output_path = os_lib.pathjoin(output_path, proc_name)
    except DataJointError:
        pass

    if 'round' in key:
        dataset_name += f'-round{key["round"]}'
    if 'fov' in key:
        dataset_name += f'-fov{key["fov"]}'

    output_path = os_lib.pathjoin(output_path, dataset_name)
    return dataset_name, output_path


def get_tmp_dir():
    """Top-level directory for local temp workspace."""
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
    collection_name: varchar(256)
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

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & {'collection_complete': True}

    def make(self, key):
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
                        # TODO: Get the dapi information from a file.
                        channel_description = 'dapi' if chn == num_channels - 1 else 'unknown'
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
    stitching_method: varchar(64)
    stitching_max_displacement_x = NULL: int
    stitching_max_displacement_y = NULL: int
    stitching_max_displacement_z = NULL: int

    stitching_params_ts = CURRENT_TIMESTAMP : timestamp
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
        return (super().key_source * ImageCollectionMetadata) & Processing

    def make(self, key):
        # Get metadata from previous tables.
        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        xml_filename = (AcquisitionRound & key).fetch1('round_terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')
        params = params_fetch(StitchingParams, key)

        # Read input data.
        dset_name, path = dset_info('stitching', key)
        tmp_dir = get_tmp_dir()
        files_needed = [xml_filename] + list(raw_filename_list)
        with io_lib.FileLevel(tmp_dir, files_needed) as flevel:
            xml_filename_local = flevel.filename_map[xml_filename]
            # Perform stitching and write output.
            # For performance reasons, the algorithm and output-writing are simultaneous
            stitching.run(xml_filename_local, dapi_channel, voxel_size_zyx_nm, path, dset_name, params)

        # Update and insert job key.
        key['stitched_path'] = path
        self.insert1(key)


@SCHEMA
class RegistrationParams(dj.Manual):
    """Parameters governing how registration is performed."""
    definition = """
    registration_params_id: int auto_increment
    ---
    registration_method: varchar(32)
    registration_base_round: int
    registration_upsample_factor = NULL: int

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
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):
        dset_name, path = dset_info('registration', key)

        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        logging.info('DAPI channel: %d', dapi_channel)

        method, base_round, upsample_factor = (RegistrationParams & key).fetch1('registration_method',
                                                                                'registration_base_round',
                                                                                'registration_upsample_factor')
        if method != 'fft_translation':
            raise ThickPipelineError('Unknown registration method: %s' % method)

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

        data, voxel_size = cloud_volume.read_from_path(volume)  # 4d, including channel dimension
        dapi_base_data, _ = cloud_volume.read_channel_from_path(base_volume, dapi_channel)  # 3d: No channel dimension

        min_shape = list(map(min, zip(data.shape[1:], dapi_base_data.shape)))
        logging.info('Cropping data.shape=%s and base_data.shape=%s to %s', data.shape[1:], dapi_base_data.shape,
                     min_shape)

        data = np.resize(data, [data.shape[0]] + min_shape)  # Do not reshape in channel dimension
        dapi_base_data = np.resize(dapi_base_data, min_shape)

        reg_shift, error, diffphase, registered_data = registration.register_volume_to_dapi(
            dapi_base_data, data, dapi_channel, upsample_factor)
        cloud_volume.create(registered_data, voxel_size, path, dset_name)

        key['registration_shift_z'] = reg_shift[0]
        key['registration_shift_y'] = reg_shift[1]
        key['registration_shift_x'] = reg_shift[2]
        key['registration_error'] = error[0]
        key['registration_diffphase'] = diffphase
        key['registered_round_path'] = path
        self.insert1(key)


@SCHEMA
class NucleiDetectionParams(dj.Manual):
    """Parameterization of nuclei detection methods."""
    definition = """
    nuclei_detection_params_id: int auto_increment
    ---
    nuclei_detection_median_filter_size_nm: int
    nuclei_detection_gaussian_filter_sigma_nm: int
    nuclei_detection_threshold_method: varchar(64)
    nuclei_detection_clip_sigma = NULL: float
    nuclei_detection_hysteresis_lo_sigma = NULL: float
    nuclei_detection_hysteresis_hi_sigma = NULL: float
    nuclei_detection_fill_radius_nm: int

    nuclei_detection_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (nuclei_detection_median_filter_size_nm, nuclei_detection_gaussian_filter_sigma_nm, nuclei_detection_threshold_method, nuclei_detection_clip_sigma, nuclei_detection_hysteresis_lo_sigma, nuclei_detection_hysteresis_hi_sigma, nuclei_detection_fill_radius_nm)
    """


@SCHEMA
class NucleiDetection(dj.Computed):
    """Locations of detected nuclei."""
    definition = """
    -> StitchedRound.proj(nuclei_detection_round='round')
    -> NucleiDetectionParams
    ---
    nuclei_detection_threshold_lo: float
    nuclei_detection_threshold_hi: float
    nuclei_detection_smoothed_data_path: varchar(1024)
    nuclei_detection_nuclei_mask_path: varchar(1024)

    nuclei_detection_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict to the subset requested by the Processing table.  Only detect and segment base round."""
        # TODO: Get base round from metadata.
        return super().key_source & (Processing * ProcessingParams) & {'nuclei_detection_round': 0}

    def make(self, key):
        # Get metadata from previous tables.
        round_restrict = {'round': key['nuclei_detection_round']}
        cloud_volume_path = (StitchedRound & key & round_restrict).fetch1('stitched_path')
        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & round_restrict & {
            'channel_description': 'dapi'
        }).fetch1('channel')
        param_dct = params_fetch(NucleiDetectionParams, key)

        # Read input data.
        data, voxel_size = cloud_volume.read_channel_from_path(cloud_volume_path, dapi_channel)

        # Perform analysis.
        # TODO: Figure out automated way to change from nm to pixels.  Do not leave both in the dct.
        median_size = param_dct['nuclei_detection_median_filter_size_nm'] / voxel_size
        param_dct['nuclei_detection_median_filter_size'] = median_size.astype(np.int)
        gaussian_size = param_dct['nuclei_detection_gaussian_filter_sigma_nm'] / voxel_size
        param_dct['nuclei_detection_gaussian_filter_sigma'] = gaussian_size.astype(np.int)
        fill_radius = param_dct['nuclei_detection_fill_radius_nm'] / voxel_size[1]
        param_dct['nuclei_detection_fill_radius'] = fill_radius
        smoothed_data, nuclei, threshold_lo, threshold_hi = nuclei_detection.run(data, param_dct)

        # Write output data.
        smoothed_name, smoothed_path = dset_info('nuclei_detection_smoothed_data', key)
        cloud_volume.create_single_channel(smoothed_data, voxel_size, smoothed_path, smoothed_name)
        nuclei_name, nuclei_path = dset_info('nuclei_detection_nuclei_mask', key)
        cloud_volume.create_single_channel(nuclei, voxel_size, nuclei_path, nuclei_name)

        # Update and insert job key.
        key['nuclei_detection_threshold_lo'] = threshold_lo
        key['nuclei_detection_threshold_hi'] = threshold_hi
        key['nuclei_detection_smoothed_data_path'] = smoothed_path
        key['nuclei_detection_nuclei_mask_path'] = nuclei_path
        self.insert1(key)


@SCHEMA
class NucleiSegmentationParams(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuclei_segmentation_params_id: int auto_increment
    ---
    nuclei_segmentation_method: varchar(64)
    nuclei_segmentation_maxima_method: varchar(64)
    nuclei_segmentation_metric: varchar(64)
    nuclei_segmentation_footprint_nm: int
    nuclei_segmentation_connectivity_nm: int
    nuclei_segmentation_watershed_parallel: tinyint

    nuclei_segmentation_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (nuclei_segmentation_method, nuclei_segmentation_maxima_method, nuclei_segmentation_metric, nuclei_segmentation_footprint_nm, nuclei_segmentation_connectivity_nm, nuclei_segmentation_watershed_parallel)
    """


@SCHEMA
class NucleiSegmentation(dj.Computed):
    """Labelled image of detected nuclei."""
    definition = """
    -> NucleiDetection
    -> NucleiSegmentationParams
    ---
    nuclei_segmentation_path: varchar(1024)
    nuclei_segmentation_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict to the subset requested by the Processing table."""
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):
        # Get metadata from previous tables.
        smoothed_path = (NucleiDetection & key).fetch1('nuclei_detection_smoothed_data_path')
        nuclei_path = (NucleiDetection & key).fetch1('nuclei_detection_nuclei_mask_path')
        param_dct = params_fetch(NucleiSegmentationParams, key)

        # Read input data.
        smoothed_data, voxel_size = cloud_volume.read_channel_from_path(smoothed_path, 0)
        nuclei_mask, _ = cloud_volume.read_channel_from_path(nuclei_path, 0)

        # Perform analysis.
        # TODO: Figure out automated way to change from nm to pixels.
        footprint = param_dct['nuclei_segmentation_footprint_nm'] / voxel_size
        param_dct['nuclei_segmentation_footprint'] = footprint.astype(np.int)
        # For connectivity, just want x (1) or y (1) dimension, which are the same
        connectivity = param_dct['nuclei_segmentation_connectivity_nm'] / voxel_size[1]
        param_dct['nuclei_segmentation_connectivity'] = connectivity

        segments = nuclei_segmentation.run(smoothed_data, nuclei_mask, voxel_size, param_dct)
        segments = cell_segmentation.randomize_labels(segments)

        # Write output data.
        dataset_name, dataset_path = dset_info('nuclei_segmentation', key)
        cloud_volume.create_single_channel(segments, voxel_size, dataset_path, dataset_name)

        # Update and insert job key.
        key['nuclei_segmentation_path'] = dataset_path
        self.insert1(key)


@SCHEMA
class NucleiSegmentationAnalysisParams(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuclei_segmentation_analysis_params_id: int auto_increment
    ---
    nuclei_segmentation_analysis_min_pixel_count: int

    nuclei_segmentation_analysis_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (nuclei_segmentation_analysis_min_pixel_count)
    """


@SCHEMA
class NucleiSegmentationAnalysis(dj.Computed):
    """Calculates the centroids of labelled areas in segmentation images."""
    definition = """
    -> NucleiSegmentation
    -> NucleiSegmentationAnalysisParams
    """

    class Data(dj.Part):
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
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):
        # Get metadata from previous tables.
        # Several upstream tables are based on round, not `nuclei_segmentation_round`, so we must change the
        # restriction to use `round`.
        round_restrict = {'round': key['nuclei_detection_round']}
        dapi_query = ImageCollectionMetadata.RoundMetadata & key & round_restrict & {'channel_description': 'dapi'}
        dapi_channel = dapi_query.fetch1('channel')
        image_volume_path = (StitchedRound & key & round_restrict).fetch1('stitched_path')
        # Segmentation does not need the round_restrict, since it is based on `nuclei_detection_round`
        segmentation_path = (NucleiSegmentation & key).fetch1('nuclei_segmentation_path')
        min_pixel_count = (NucleiSegmentationAnalysisParams
                           & key).fetch1('nuclei_segmentation_analysis_min_pixel_count')

        # Read input data.
        image, _ = cloud_volume.read_channel_from_path(image_volume_path, dapi_channel)
        segmentation, _ = cloud_volume.read_channel_from_path(segmentation_path, channel=0)

        # Perform analysis.
        segmentation_stats_df = cell_segmentation.calculate_stats(image, segmentation, min_pixel_count)

        # Insert data into database.
        self.insert1(key)
        chunked_write(self.Data(), key, segmentation_stats_df)


@SCHEMA
class CellBodySegmentationParams(dj.Manual):
    """Parameterization of algorithms used for cell body segmentation."""
    definition = """
    cell_body_segmentation_params_id: int auto_increment
    ---

    cell_body_segmentation_method: varchar(32)
    cell_body_segmentation_dilation_size_nm: int

    cell_body_segmentation_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (cell_body_segmentation_method, cell_body_segmentation_dilation_size_nm)
    """


@SCHEMA
class CellBodySegmentation(dj.Computed):
    """Labelled image of detected cell bodies."""
    definition = """
    -> NucleiSegmentation
    -> CellBodySegmentationParams
    ---
    cell_body_segmentation_path: varchar(1024)
    cell_body_segmentation_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict to the subset requested by the Processing table."""
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):
        # Get metadata from previous tables.
        cloud_volume_path = (NucleiSegmentation & key).fetch1('nuclei_segmentation_path')
        param_dct = params_fetch(CellBodySegmentationParams, key)

        # Read input data.
        data, voxel_size = cloud_volume.read_channel_from_path(cloud_volume_path, 0)

        # Perform analysis.
        result = cell_body_segmentation.run(data, voxel_size, param_dct)

        # Write output data.
        dataset_name, dataset_path = dset_info('cell_body_segmentation', key)
        cloud_volume.create_single_channel(result, voxel_size, dataset_path, dataset_name)

        # Update and insert job key.
        key['cell_body_segmentation_path'] = dataset_path
        self.insert1(key)


@SCHEMA
class CellBodySegmentationAnalysisParams(dj.Manual):
    """Parameters governing how cell body analysis is performed."""
    definition = """
    cell_body_segmentation_analysis_params_id: int auto_increment
    ---
    cell_body_segmentation_analysis_method: varchar(64)

    cell_body_segmentation_analysis_params_ts = CURRENT_TIMESTAMP : timestamp
    """


@SCHEMA
class CellBodySegmentationAnalysis(dj.Computed):
    """Calculate properties of cell body segments."""
    definition = """
    -> CellBodySegmentation
    -> RegisteredRound
    -> CellBodySegmentationAnalysisParams
    ---
    cell_body_segmentation_analysis_ts = CURRENT_TIMESTAMP : timestamp
    """

    class Data(dj.Part):
        """Pixels per cell body."""
        definition = """
        -> master
        segment_label: int
        channel: int
        ---
        cell_body_pixel_count: float
        cell_body_pixel_sum: float
        """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):
        # Get metadata from previous tables.
        dapi_channel = (ImageCollectionMetadata.RoundMetadata & key & {'channel_description': 'dapi'}).fetch1('channel')
        cell_path = (CellBodySegmentation & key).fetch1('cell_body_segmentation_path')
        reg_path = (RegisteredRound & key).fetch1('registered_round_path')
        method = (CellBodySegmentationAnalysisParams & key).fetch1('cell_body_segmentation_analysis_method')

        if method != 'standard':
            raise ThickPipelineError('Unknown Cell Segmentation Analysis method: %s' % method)

        # Read input data.
        reg_vol, _ = cloud_volume.read_from_path(reg_path)
        cell_vol, _ = cloud_volume.read_channel_from_path(cell_path, 0)

        # Do analysis.
        cellbody_stats_df = cell_segmentation.cellbody_seg_ana_count_sig_pixels(reg_vol, cell_vol, dapi_channel)

        # Write data.
        self.insert1(key)
        chunked_write(self.Data(), key, cellbody_stats_df)


@SCHEMA
class CellBodySegmentationAnalysisVizParams(dj.Manual):
    """Parameters governing how cell body analysis is performed."""
    definition = """
    cell_body_segmentation_analysis_viz_params_id: int auto_increment
    ---
    cell_body_segmentation_analysis_viz_method: varchar(32)

    cell_body_segmentation_analysis_viz_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (cell_body_segmentation_analysis_viz_method)
    """


@SCHEMA
class CellBodySegmentationAnalysisViz(dj.Computed):
    """Turn cell body properties into cloud volumes for visualization."""
    definition = """
    -> NucleiSegmentation
    -> CellBodySegmentationAnalysis
    -> CellBodySegmentationAnalysisVizParams
    ---
    cell_body_segmentation_analysis_viz_path: varchar(1024)

    cell_body_segmentation_analysis_viz_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & (Processing * ProcessingParams)

    def make(self, key):

        # Get metadata and data from previous tables.
        method = (CellBodySegmentationAnalysisVizParams & key).fetch1('cell_body_segmentation_analysis_viz_method')
        nuc_path = (NucleiSegmentation & key).fetch1('nuclei_segmentation_path')

        # Read input data.
        stats_df = (CellBodySegmentationAnalysis.Data & key & f'{method} > 0').fetch(format='frame')
        nuc_labels, voxel_size = cloud_volume.read_channel_from_path(nuc_path, 0)

        # Preprocess data to remove the many index columns which are constant and unneeded
        # (collection_name, round, analysis parameters, etc)
        levels_to_remove = list(set(stats_df.index.names) - {'segment_label', 'channel'})
        stats_df = stats_df.droplevel(levels_to_remove)
        series = stats_df[method]

        # Do analysis.
        cellbody_labels = cell_segmentation.cellbody_scale_labels(nuc_labels, series)

        # Write output data.
        dset_name, path = dset_info('cell_body_segmentation_analysis_viz', key)
        cloud_volume.create(cellbody_labels, voxel_size, path, dset_name)

        # Update and insert job key.
        key['cell_body_segmentation_analysis_viz_path'] = path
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

    @property
    def key_source(self):
        """Restrict incoming keys to those containing metadata."""
        return super().key_source * ImageCollectionMetadata

    def make(self, key):
        # Get metadata from previous tables.
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        fname = (AcquisitionRound.Fov & key).fetch1('fov_filename')

        # Read input data.
        tmp_dir = get_tmp_dir()
        with io_lib.FileLevel(tmp_dir, [fname]) as flevel:
            local_fname = flevel.filename_map[fname]
            data_czyx = io_lib.read_ims(local_fname)

        # Write output data.
        dset_name, path = dset_info('cloud_fov', key)
        cloud_volume.create(data_czyx, voxel_size_zyx_nm, path, dset_name)

        # Update job key and insert.
        key['fov_path'] = path
        self.insert1(key)


@SCHEMA
class ProcessingParams(dj.Manual):
    """A single set of processing parameters."""
    definition = """
    processing_params_name: varchar(256)
    ---
    -> StitchingParams
    -> RegistrationParams
    -> NucleiDetectionParams
    -> NucleiSegmentationParams
    -> NucleiSegmentationAnalysisParams
    -> CellBodySegmentationParams
    -> CellBodySegmentationAnalysisParams
    -> CellBodySegmentationAnalysisVizParams

    processing_params_ts = CURRENT_TIMESTAMP : timestamp

    unique index (stitching_params_id, nuclei_detection_params_id, nuclei_segmentation_params_id, nuclei_segmentation_analysis_params_id, registration_params_id, cell_body_segmentation_params_id, cell_body_segmentation_analysis_params_id, cell_body_segmentation_analysis_viz_params_id)
    """


@SCHEMA
class Processing(dj.Manual):
    """Expected processings of image collections using desired processing params."""
    definition = """
    processing_id: int auto_increment
    ---
    -> ImageCollection
    -> ProcessingParams

    processing_ts = CURRENT_TIMESTAMP : timestamp
    unique index (collection_name, processing_params_name)
    """


TABLES_TO_POPULATE = [
    ImageCollectionMetadata,
    StitchedRound,
    RegisteredRound,
    NucleiDetection,
    NucleiSegmentation,
    NucleiSegmentationAnalysis,
    CellBodySegmentation,
    CellBodySegmentationAnalysis,
    CellBodySegmentationAnalysisViz,
    #CloudVolumeFov,
]
