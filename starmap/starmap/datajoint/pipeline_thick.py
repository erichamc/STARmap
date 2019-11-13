"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import json

import datajoint as dj
import h5py
import numpy as np

from starmap.common import cell_segmentation, cloud_volume, ims_lib, io_lib, os_lib, registration
from starmap.stitching import ims_stitch

dj.config["enable_python_native_blobs"] = True

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,
CLOUD_VOLUME_DIR = 'cloud_volume'

SCHEMA = dj.schema('dev_starmap', locals())


class PipelineError(Exception):
    pass


# TODO: Need to add parameter keys.
def output_path(output_dir, processing, name, rnd, fov=None):
    """Standard path for output data."""
    dataset_name = output_dataset_name(processing, name, rnd, fov)
    return f'{output_dir}/{processing}/{name}/{dataset_name}'


def output_dataset_name(processing, name, rnd, fov=None):
    dataset_name = f'{processing}-{name}-round{rnd:02}'
    if fov is not None:
        dataset_name += f'-fov{fov:03}'
    return dataset_name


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
    acquisition_ts: timestamp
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
class ImageCollectionMetadata(dj.Computed):
    """Global information about collection of images."""
    definition = """
    -> ImageCollection
    ---
    voxel_size_z_nm: int
    voxel_size_y_nm: int
    voxel_size_x_nm: int
    """

    class ChannelMetadata(dj.Part):
        definition = """
        -> AcquisitionRound
        channel: int
        ---
        excitation_wavelength_nm: int
        emission_wavelength_nm: int
        channel_metadata: blob
        """

    class FovMetadata(dj.Part):
        definition = """
        -> AcquisitionRound.Fov
        ---
        fov_metadata: blob
    """

    def make(self, key):
        collection_complete = (ImageCollection & key).fetch1('collection_complete')
        if not collection_complete:
            return

        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        fovs = (AcquisitionRound.Fov & key).fetch('round', 'fov', 'fov_filename', as_dict=True)
        fov_filenames = [f['fov_filename'] for f in fovs]

        with io_lib.FileLevel(env['worker_tmp_dir'], fov_filenames) as flevel:
            for fov_dct in fovs:
                rnd = fov_dct['round']
                fov = fov_dct['fov']
                fov_filename = fov_dct['fov_filename']
                filename = flevel.filename_map[fov_filename]

                with h5py.File(filename, 'r') as h5_file:
                    metadata = ims_lib.get_metadata(h5_file)

                fov_key = dict(key, round=rnd, fov=fov, fov_metadata=json.dumps(metadata))
                ImageCollectionMetadata.FovMetadata().insert1(fov_key)

                info_md = metadata['DataSetInfo']
                if fov == 0:
                    num_channels = info_md['CustomData']['NumberOfChannels']
                    for chn in range(num_channels):
                        chn_md = info_md[f'Channel {chn}']
                        chn_key = dict(key,
                                       round=rnd,
                                       channel=chn,
                                       channel_metadata=json.dumps(chn_md),
                                       excitation_wavelength_nm=chn_md['LSMExcitationWavelength'],
                                       emission_wavelength_nm=chn_md['LSMEmissionWavelength'])
                        ImageCollectionMetadata.ChannelMetadata().insert1(chn_key)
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
class StitchedRound(dj.Computed):
    """An image stitched from all the FOVs in one round."""
    definition = """
    -> AcquisitionRound
    ---
    cloud_volume_round_path: varchar(1024)  # Cloud Volume containing fully stiched aquisition round
    stitched_image_ts = CURRENT_TIMESTAMP : timestamp
    """

    def make(self, key):
        if len(ImageCollectionMetadata & key) == 0:
            return

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')

        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        collection_name = key['collection_name']
        rnd = key['round']

        xml_filename = (AcquisitionRound & key).fetch1('terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')

        dapi_channel = 4  # TODO: Figure out where to store this

        path = output_path(env['output_data_dir'], 'cloud_volume', collection_name, rnd)
        dset_name = output_dataset_name('cloud_volume', collection_name, rnd)

        files_needed = [xml_filename] + list(raw_filename_list)

        with io_lib.FileLevel(env['worker_tmp_dir'], files_needed) as flevel:
            xml_filename_local = flevel.filename_map[xml_filename]
            stitched_dir = ims_stitch.terastitch(xml_filename_local, dapi_channel)
            tiffs = os_lib.glob(os_lib.pathjoin(stitched_dir, '*', '*', '*', '*', '*.tif'))
            if not tiffs:
                raise RuntimeError('No output found from stitching')
            cloud_volume.create_from_dir(stitched_dir, voxel_size_zyx_nm, path, dset_name)

        key['cloud_volume_round_path'] = path
        self.insert1(key)


@SCHEMA
class NucleiSegmentationParameters(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuclei_seg_param_group_id: int auto_increment
    ---
    watershed_filter_size_nm: int
    watershed_smoothing_size_nm: int
    watershed_fill_radius_nm: int
    watershed_local_max_footprint_nm: int
    watershed_connectivity_nm: int

    nuclei_seg_params_ts = CURRENT_TIMESTAMP : timestamp
    """


@SCHEMA
class NucleiSegmentation(dj.Computed):
    """Image Mask and locations of nuclei extracted from stitched image."""
    definition = """
    -> StitchedRound
    -> NucleiSegmentationParameters
    ---
    nuclei_seg_areas_path: varchar(1024)
    nuclei_seg_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing & {'round': 0}

    def make(self, key):
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        processing_id = (Processing & key).fetch1('processing_id')

        collection_name = key['collection_name']
        rnd = key['round']

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        dapi_channel = 4  # TODO: Find a place to store this

        cloud_volume_path = (StitchedRound & key).fetch1('cloud_volume_round_path')
        param_list = [
            'watershed_filter_size_nm', 'watershed_smoothing_size_nm', 'watershed_fill_radius_nm',
            'watershed_local_max_footprint_nm', 'watershed_connectivity_nm'
        ]
        param_fetch = (NucleiSegmentationParameters & key).fetch1(*param_list)
        param_dct = dict(zip(param_list, param_fetch))

        data_zyx = cloud_volume.read_from_path(cloud_volume_path, dapi_channel)

        results = cell_segmentation.run(data_zyx, voxel_size_zyx_nm, param_dct)
        areas = results['areas']
        areas = cell_segmentation.randomize_labels(areas)
        areas = areas.astype(np.uint32)  # Image comes back as int32, but cloud-volume needs uint32
        areas = np.expand_dims(areas, axis=0)  # Add color dimension

        processing = f'nuclei_segmentation-proc{processing_id}'
        path = output_path(env['output_data_dir'], processing, collection_name, rnd)
        dset_name = output_dataset_name(processing, collection_name, rnd)

        cloud_volume.create(areas, voxel_size_zyx_nm, path, dset_name)

        key['nuclei_seg_areas_path'] = path
        self.insert1(key)


@SCHEMA
class NucSegAnaParams(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuc_seg_ana_params_id: int auto_increment
    ---
    nuc_seg_ana_min_pixel_count: int

    nuc_seg_ana_params_ts = CURRENT_TIMESTAMP : timestamp
    """


@SCHEMA
class NucSegAna(dj.Computed):
    """Calculates the centroids of labelled areas in segmentation images."""
    definition = """
    -> NucleiSegmentation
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
        dapi_channel = 4  # TODO: Find a place to store this

        image_volume_path = (StitchedRound & key).fetch1('cloud_volume_round_path')
        image = cloud_volume.read_from_path(image_volume_path, dapi_channel)

        segmentation_path = (NucleiSegmentation & key).fetch1('nuclei_seg_areas_path')
        segmentation = cloud_volume.read_from_path(segmentation_path,
                                                   channel=0)  # Only one channel in segmentation image

        min_pixel_count = (NucSegAnaParams & key).fetch1('nuc_seg_ana_min_pixel_count')

        segmentation_stats_df = cell_segmentation.calculate_stats(image, segmentation, min_pixel_count)
        # Add primary key values to the Dataframe, and set its index to match table index.
        for key_name, value in key.items():
            segmentation_stats_df[key_name] = value
        segmentation_stats_df.set_index(self.NucSegDetails.primary_key, inplace=True)

        self.insert1(key)

        num_chunks = 500
        for index in range(0, segmentation_stats_df.shape[0], num_chunks):
            df_chunk = segmentation_stats_df[index:index + num_chunks]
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
    """


@SCHEMA
class RegisteredRound(dj.Computed):
    """Images after registering to round 0."""
    definition = """
    -> StitchedRound
    -> RegistrationParams
    ---
    registered_round_path: varchar(1024)
    registered_round_ts = CURRENT_TIMESTAMP : timestamp
    """

    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        dapi_channel = 4  # TODO: Find a place to store this
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        collection_name = key['collection_name']
        rnd = key['round']
        processing = 'register%s' % key['registration_params_id']
        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')
        voxel_size_zyx_nm = np.array(voxel_size_zyx_nm)

        method, base_round, upsample_factor = (RegistrationParams & key).fetch('registration_method',
                                                                               'registration_base_round',
                                                                               'registration_upsample_factor')
        if method != 'fft_translation':
            raise PipelineError('Unknown registration method: %s' % method)

        volume = (StitchedRound & key).fetch1('cloud_volume_round_path')
        if key['round'] == base_round:
            key['registered_round_path'] = volume
            self.insert1(key)
            return

        base_key = {**key, 'round': base_round}
        base_volume = (StitchedRound & base_key).fetch1('cloud_volume_round_path')

        data = cloud_volume.read_from_path(volume, dapi_channel)
        base_data = cloud_volume.read_from_path(base_volume, dapi_channel)
        reg_shift, error, diffphase, registered_data = registration.register_rounds(data, base_data, upsample_factor)

        path = output_path(env['output_data_dir'], processing, collection_name, rnd)
        dset_name = output_dataset_name(processing, collection_name, rnd)
        cloud_volume.create(registered_data, voxel_size_zyx_nm, path, dset_name)

        key['registration_shift_z'] = reg_shift[0]
        key['registration_shift_y'] = reg_shift[1]
        key['registration_shift_x'] = reg_shift[2]
        key['registration_error'] = error[0]
        key['registration_diffphase'] = diffphase
        key['registered_round_path'] = path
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
        # TODO: Move this into key source.
        if len(ImageCollectionMetadata & key) == 0:
            return

        voxel_size_zyx_nm = (ImageCollectionMetadata & key).fetch1('voxel_size_z_nm', 'voxel_size_y_nm',
                                                                   'voxel_size_x_nm')

        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        collection_name = key['collection_name']
        rnd = key['round']
        fov = key['fov']

        fname = (AcquisitionRound.Fov & key).fetch1('fov_filename')

        with io_lib.FileLevel(env['worker_tmp_dir'], [fname]) as flevel:
            local_fname = flevel.filename_map[fname]
            data_czyx = io_lib.read_ims(local_fname)

        path = output_path(env['output_data_dir'], 'cloud_volume', collection_name, rnd, fov)
        dset_name = output_dataset_name('cloud_volume', collection_name, rnd, fov)

        cloud_volume.create(data_czyx, voxel_size_zyx_nm, path, dset_name)
        key['cloud_volume_fov_path'] = path
        self.insert1(key)


@SCHEMA
class Processing(dj.Manual):
    """Desired Pipeline Processing."""
    definition = """
    processing_id: int auto_increment
    ---
    -> ImageCollection
    -> [nullable] NucleiSegmentationParameters
    -> [nullable] NucSegAnaParams
    -> [nullable] RegistrationParams

    processing_ts = CURRENT_TIMESTAMP : timestamp
    unique index (collection_name, nuclei_seg_param_group_id, nuc_seg_ana_params_id)
    """