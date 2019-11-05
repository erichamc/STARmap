"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import json
import logging
import os
import subprocess
import tempfile

import datajoint as dj
import h5py
import numpy as np

from starmap.common import cell_segmentation
from starmap.common import cloud_volume
from starmap.common import ims_lib
from starmap.common import io_lib
from starmap.common import os_lib
from starmap.stitching import ims_stitch

dj.config["enable_python_native_blobs"] = True

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,
CLOUD_VOLUME_DIR = 'cloud_volume'

SCHEMA = dj.schema('dev_starmap', locals())


# TODO: Need to add parameter keys.
def output_path(output_dir, processing, name, rnd, fov=None):
    """Standard path for output data."""
    dataset_name = output_dataset_name(processing, name, rnd, fov)
    return f'{output_dir}/{processing}/{name}/{dataset_name}'

def output_dataset_name(processing, name, rnd, fov):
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

        with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
            cmd = ['gsutil', '-m', 'cp'] + fov_filenames + [temp_dir]
            subprocess.run(cmd, check=True)
            for fov_dct in fovs:
                rnd = fov_dct['round']
                fov = fov_dct['fov']
                remote_filename = fov_dct['fov_filename']
                basename = os_lib.basename(remote_filename)
                filename = os_lib.pathjoin(temp_dir, basename)
                with h5py.File(filename, 'r') as hf:
                    metadata = ims_lib.get_metadata(hf)

                fov_key = dict(key, round=rnd, fov=fov, fov_metadata=json.dumps(metadata))
                ImageCollectionMetadata.FovMetadata().insert1(fov_key)

                info = metadata['DataSetInfo']

                if fov == 0:
                    num_channels = info['CustomData']['NumberOfChannels']
                    for chn in range(num_channels):
                        chn_metadata = info[f'Channel {chn}']
                        ex_wavelength_nm = chn_metadata['LSMExcitationWavelength']
                        em_wavelength_nm = chn_metadata['LSMEmissionWavelength']
                        chn_key = dict(key,
                                       round=rnd,
                                       channel=chn,
                                       channel_metadata=json.dumps(chn_metadata),
                                       excitation_wavelength_nm=ex_wavelength_nm,
                                       emission_wavelength_nm=em_wavelength_nm)
                        ImageCollectionMetadata.ChannelMetadata().insert1(chn_key)
                    if rnd == 0:
                        img_metadata = info['Image']
                        voxel_size_nm = np.zeros(3, np.float64)
                        for dim_index, dim_name in enumerate(['X', 'Y', 'Z']):
                            extent = img_metadata['ExtMax%d' % dim_index] - img_metadata['ExtMin%d' % dim_index]
                            pixels = img_metadata[dim_name]
                            voxel_size_nm[dim_index] = 1000 * extent / pixels

                        coll_key = dict(key,
                                        voxel_size_x_nm=voxel_size_nm[0],
                                        voxel_size_y_nm=voxel_size_nm[1],
                                        voxel_size_z_nm=voxel_size_nm[2])
                        self.insert1(coll_key)




# @SCHEMA
# class StitchedRound(dj.Computed):
#     """An image stitched from all the FOVs in one round."""
#     definition = """
#     -> AcquisitionRound
#     ---
#     cloud_volume_round_path: varchar(1024)  # Cloud Volume containing fully stiched aquisition round
#     stitched_image_ts = CURRENT_TIMESTAMP : timestamp
#     """
#     def make(self, key):
#         df_env = Environment().fetch(format='frame')
#         env = df_env.to_dict()['value']

#         collection_name = (ImageCollection & key).fetch1('collection_name')
#         rnd, xml_filename, dapi_channel = (AcquisitionRound & key).fetch1('round',
#                                                                           'terastitcher_xml_filename',
#                                                                           'dapi_channel')
#         raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')

#         with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
#             logging.info('Copying data to local directory: %s', temp_dir)
#             cmd = ['gsutil', '-m', 'cp', xml_filename] + list(raw_filename_list) + [temp_dir]
#             subprocess.run(cmd, check=True)
#             xml_filename_local = os.path.join(temp_dir, os.path.basename(xml_filename))

#             stitched_dir = ims_stitch.terastitch(xml_filename_local, dapi_channel)

#             voxel_size_nm = (ImageCollection & key).fetch1('voxel_z_nm', 'voxel_y_nm', 'voxel_x_nm')
#             path = output_path(env['output_data_dir'], 'cloud_volume', collection_name, rnd)
#             dset_name = f'{collection_name}-rnd{rnd}'
#             cloud_volume.create_from_dir(stitched_dir, voxel_size_nm, path, dset_name)
#         key['cloud_volume_round_path'] = path
#         self.insert1(key)

# @SCHEMA
# class NucleiSegmentationParameters(dj.Manual):
#     """Parameterization of the algorithms used for segmentation of nuclei."""
#     definition = """
#     nuclei_seg_param_group_id: int auto_increment
#     ---
#     watershed_filter_size_nm: int
#     watershed_smoothing_size_nm: int
#     watershed_fill_radius_nm: int
#     watershed_footprint_nm: int
#     nuclei_seg_params_ts = CURRENT_TIMESTAMP : timestamp
#     """

# @SCHEMA
# class NucleiSegmentation(dj.Computed):
#     """Image Mask and locations of nuclei extracted from stitched image."""
#     definition = """
#     -> StitchedRound
#     -> NucleiSegmentationParameters
#     ---
#     nuclei_seg_thresholded_path: varchar(1024)
#     nuclei_seg_filled_path: varchar(1024)
#     nuclei_seg_areas_path: varchar(1024)
#     nuclei_seg_mask_path: varchar(1024)
#     nuclei_seg_colorized_path: varchar(1024)
#     nuclei_seg_ts = CURRENT_TIMESTAMP : timestamp
#     """
#     @property
#     def key_source(self):
#         """Restrict incoming keys to the subset requested by the Processing table."""
#         return super().key_source & Processing

#     def make(self, key):
#         df_env = Environment().fetch(format='frame')
#         env = df_env.to_dict()['value']

#         voxel_size_nm = (ImageCollection & key).fetch1('voxel_z_nm', 'voxel_y_nm', 'voxel_x_nm')
#         voxel_size_nm = np.array(voxel_size_nm)
#         dapi_channel = (AcquisitionRound & key).fetch1('dapi_channel')
#         name, rnd, fname = (StitchedRound & key).fetch1('collection_name',
#                                                         'round',
#                                                         'stitched_filename')
#         params = (NucleiSegmentationParameters & key).fetch1('watershed_filter_size_nm',
#                                                              'watershed_smoothing_size_nm',
#                                                              'watershed_fill_radius_nm',
#                                                              'watershed_footprint_nm')
#         filter_size_nm, smoothing_size_nm, fill_radius_nm, footprint_nm = params

#         to_int = lambda v: np.ceil(v).astype(np.int)

#         filter_size = to_int(filter_size_nm / voxel_size_nm)
#         smoothing_size = to_int(smoothing_size_nm / voxel_size_nm)
#         fill_radius = to_int(fill_radius_nm / voxel_size_nm[2])  # Fill radius is just based on xy size.
#         footprint = to_int(footprint_nm / voxel_size_nm)

#         data = None  # Get from Cloud Volume
#         results = cell_segmentation.run(data, filter_size, smoothing_size, fill_radius, footprint)

#         cloud_volume.create(watershed, voxel_size_nm, path, dset_name)



# # class nuclei_segLocations(dj.Part):
# #     """Location information about nuclei_segs in the mask."""
# #     definition = """
# #     -> nuclei_segs
# #     nuclei_seg_id: int
# #     ---
# #     nuclei_seg_z: float
# #     nuclei_seg_y: float
# #     nuclei_seg_x: float
# #     """
#         # # Parameters for chunking image to process regions in parallel.
#         # block_xy = 256
#         # overlap = 32

#         # # Parameters for determining cell bodies.
#         # cell_dilation = 4
#         # areas = results['areas']
#         # pixel_lists = cell_segmentation.get_image_pixel_lists(areas, block_xy, overlap,
#         #                                                       cell_dilation)
#         # locations = [{'nuclei_seg_id': fid, 'nuclei_seg_z': fz, 'nuclei_seg_y': fy, 'nuclei_seg_x': fx}
#         #              for fid, fz, fy, fx in pixel_lists]
#         # nuclei_segs.nuclei_segLocations.insert(locations)
#         # self.insert1(key)



# @SCHEMA
# class CloudVolumeFov(dj.Computed):
#     """Cloud Volume format of a single field of view."""
#     definition = """
#     -> AcquisitionRound.Fov
#     ---
#     cloud_volume_fov_path: varchar(1024)  # Path to cloud volume data
#     cloud_volume_fov_ts = CURRENT_TIMESTAMP : timestamp
#     """
#     def make(self, key):
#         df_env = Environment().fetch(format='frame')
#         env = df_env.to_dict()['value']
#         name, rnd, fov, fname = (AcquisitionRound.Fov & key).fetch1(
#             'collection_name', 'round', 'fov', 'fov_filename')

#         with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
#             logging.info('Copying data to local directory: %s', temp_dir)
#             cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
#             subprocess.run(cmd, check=True)
#             local_fname = os.path.join(temp_dir, os.path.basename(fname))
#             raw_data, voxel_size_nm = io_lib.read_ims_and_dims(local_fname)

#         path = output_path(env['output_data_dir'], 'cloud_volume', name, rnd, fov=fov)
#         cloud_volume.create(raw_data, voxel_size_nm, path, fname)
#         key['cloud_volume_fov_path'] = path
#         self.insert1(key)


# @SCHEMA
# class Processing(dj.Manual):
#     """Desired Pipeline Processing."""
#     definition = """
#     processing_id: int auto_increment
#     ---
#     -> ImageCollection
#     -> NucleiSegmentationParameters
#     processing_ts = CURRENT_TIMESTAMP : timestamp
#     unique index (collection_name, nuclei_seg_param_group_id)
#     """