"""DataJoint pipeline for STARmap thick sections."""

# pylint: disable=no-member  # Datajoint does not play well with linting
import logging
import os
import subprocess
import tempfile

import datajoint as dj
import numpy as np

from starmap.common import cell_segmentation
from starmap.common import cloud_volume
from starmap.common import io_lib
from starmap.stitching import ims_stitch

dj.config["enable_python_native_blobs"] = True

STITCHED_DIR = 'stitched'  # Where within the data directory to store stitched images,
CLOUD_VOLUME_DIR = 'cloud_volume'

SCHEMA = dj.schema(os.environ['DJ_DB'], locals())


# TODO: Need to add parameter keys.
def output_path(output_dir, processing, name, rnd, fov=None, detail=None, ext=None):
    """Standard path for output data."""
    path = f'{output_dir}/{processing}/{name}/{processing}-{name}-round{rnd:02}'
    if fov:
        path += f'-fov{fov:03}'
    if detail:
        path += f'-{detail}'
    if ext:
        path += f'.{ext}'
    return path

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
    voxel_x_nm: float
    voxel_y_nm: float
    voxel_z_nm: float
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
    dapi_channel: int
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
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        collection_name = (ImageCollection & key).fetch1('collection_name')
        rnd, xml_filename = (AcquisitionRound & key).fetch1('round', 'terastitcher_xml_filename')
        raw_filename_list = (AcquisitionRound.Fov & key).fetch('fov_filename')

        with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', xml_filename] + list(raw_filename_list) + [temp_dir]
            subprocess.run(cmd, check=True)
            xml_filename_local = os.path.join(temp_dir, os.path.basename(xml_filename))

            stitched_local = ims_stitch.terastitch(xml_filename_local)

            stitched_remote = output_path(env['output_data_dir'], 'stitched', collection_name,
                                          rnd, ext='.tiff')

            logging.info('Copying stitched image: %s -> %s', stitched_local, stitched_remote)
            cmd = ['gsutil', '-m', 'cp', stitched_local, stitched_remote]
            subprocess.run(cmd, check=True)

        key['stitched_filename'] = stitched_remote
        self.insert1(key)

@SCHEMA
class NucleiSegmentationParameters(dj.Manual):
    """Parameterization of the algorithms used for segmentation of nuclei."""
    definition = """
    nuclei_seg_param_group_id: int auto_increment
    ---
    watershed_filter_size_nm: float
    watershed_smoothing_size_nm: float
    watershed_fill_radius_nm: float
    watershed_footprint_nm: float
    """

@SCHEMA
class NucleiSegmentation(dj.Computed):
    """Image Mask and locations of nuclei extracted from stitched image."""
    definition = """
    -> StitchedRound
    -> NucleiSegmentationParameters
    ---
    feature_thresholded_path: varchar(1024)
    feature_filled_path: varchar(1024)
    feature_areas_path: varchar(1024)
    feature_mask_path: varchar(1024)
    feature_colorized_path: varchar(1024)
    feature_ts = CURRENT_TIMESTAMP : timestamp
    """
    @property
    def key_source(self):
        """Restrict incoming keys to the subset requested by the Processing table."""
        return super().key_source & Processing

    def make(self, key):
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        voxel_size_nm = (ImageCollection & key).fetch1('voxel_z_nm', 'voxel_y_nm', 'voxel_x_nm')
        voxel_size_nm = np.array(voxel_size_nm)
        dapi_channel = (AcquisitionRound.Fov & key).fetch1('dapi_channel')
        name, rnd, fname = (StitchedRound & key).fetch1('collection_name',
                                                        'round',
                                                        'stitched_filename')
        params = (NucleiSegmentationParameters & key).fetch1('watershed_filter_size',
                                                             'watershed_smoothing_size',
                                                             'watershed_fill_radius',
                                                             'watershed_footprint')
        filter_size_nm, smoothing_size_nm, fill_radius_nm, footprint_nm = params

        to_int = lambda v: np.ceil(v).astype(np.int)

        filter_size = to_int(filter_size_nm / voxel_size_nm)
        smoothing_size = to_int(smoothing_size_nm / voxel_size_nm)
        fill_radius = to_int(fill_radius_nm / voxel_size_nm[2])  # Fill radius is just based on xy size.
        footprint = to_int(footprint_nm / voxel_size_nm)

        with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
            subprocess.run(cmd, check=True)
            local_fname = os.path.join(temp_dir, os.path.basename(fname))
            raw_data, _ = io_lib.read_ims_and_dims(local_fname)

            data = raw_data[dapi_channel]
            results = cell_segmentation.run(data, filter_size, smoothing_size, fill_radius, footprint)

            fnames = []
            for detail in ['thresholded', 'filled', 'areas', 'mask', 'colorized']:
                remote_fname = output_path(env['output_data_dir'], 'stitched', name, rnd,
                                           detail=detail, ext='.tiff')
                local_fname = os.path.join(env['worker_tmp_dir', os.path.basename(remote_fname)])
                fnames.append(local_fname)
                logging.info('Writing %s', local_fname)
                io_lib.write_imagej_tiff2(results[detail], local_fname)
                remote_dir = os.path.dirname(remote_fname)
                key[f'feature_{detail}_path'] = remote_fname

            logging.info('Copying data to remote')
            cmd = ['gsutil', '-m', 'cp'] + fnames + [remote_dir]
            subprocess.run(cmd, check=True)



# class FeatureLocations(dj.Part):
#     """Location information about features in the mask."""
#     definition = """
#     -> Features
#     feature_id: int
#     ---
#     feature_z: float
#     feature_y: float
#     feature_x: float
#     """
        # # Parameters for chunking image to process regions in parallel.
        # block_xy = 256
        # overlap = 32

        # # Parameters for determining cell bodies.
        # cell_dilation = 4
        # areas = results['areas']
        # pixel_lists = cell_segmentation.get_image_pixel_lists(areas, block_xy, overlap,
        #                                                       cell_dilation)
        # locations = [{'feature_id': fid, 'feature_z': fz, 'feature_y': fy, 'feature_x': fx}
        #              for fid, fz, fy, fx in pixel_lists]
        # Features.FeatureLocations.insert(locations)
        # self.insert1(key)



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
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']
        name, rnd, fov, fname = (AcquisitionRound.Fov & key).fetch1(
            'collection_name', 'round', 'fov', 'fov_filename')

        with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
            subprocess.run(cmd, check=True)
            local_fname = os.path.join(temp_dir, os.path.basename(fname))
            raw_data, voxel_size_nm = io_lib.read_ims_and_dims(local_fname)

        path = output_path(env['output_data_dir'], 'cloud_volume', name, rnd, fov=fov)
        cloud_volume.create(raw_data, voxel_size_nm, path, fname)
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
        df_env = Environment().fetch(format='frame')
        env = df_env.to_dict()['value']

        name, rnd, fname = (StitchedRound & key).fetch1(
            'collection_name', 'round', 'stitched_filename')

        with tempfile.TemporaryDirectory(prefix=__name__, dir=env['worker_tmp_dir']) as temp_dir:
            logging.info('Copying data to local directory: %s', temp_dir)
            cmd = ['gsutil', '-m', 'cp', fname, temp_dir]
            subprocess.run(cmd, check=True)
            local_fname = os.path.join(temp_dir, os.path.basename(fname))
            raw_data, voxel_size_nm = io_lib.read_ims_and_dims(local_fname)

        path = output_path(env['output_data_dir'], 'cloud_volume', name, rnd)
        cloud_volume.create(raw_data, voxel_size_nm, path, fname)
        key['cloud_volume_stitched_path'] = path
        self.insert1(key)


@SCHEMA
class Processing(dj.Manual):
    """Desired Pipeline Processing."""
    definition = """
    processing_id: int auto_increment
    ---
    -> NucleiSegmentationParameters
    """