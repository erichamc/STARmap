"""Library for running methods to stitch tiles of images."""
import logging
import os

import dask.array as da
import dask.diagnostics as dd
import h5py
from starmap.common import io_lib
from starmap.common import os_lib
from starmap.common import cloud_volume
from starmap.stitching import ims_stitch, flip_xml


class StitchingError(Exception):
    """Error during stitching together of the images of an acquisition round."""


def run(xml_filename, dapi_channel, voxel_size_zyx_nm, path, dset_name, params):
    """Run stitching algorithm on IMS dataset."""
    method = params['stitching_method']
    if method == 'terastitcher':
        terastitch(xml_filename, dapi_channel, voxel_size_zyx_nm, path, dset_name, params)
    elif method == 'crop':
        crop(xml_filename, voxel_size_zyx_nm, path, dset_name, params)


def terastitch(xml_filename, alignment_channel, voxel_size_zyx_nm, path, dset_name, params):
    """Run terastitcher/teraconverter to stitch images listed in xml_filename.

    Args:
      xml_filename: Name of XML filename output by microscrope with image tile information.
      alignment_channel: Channel within images to use for calculating alignment.
      voxel_size_zyx_nm: iterable of z, y, x voxel dimensions in nm
      path: path in which to store the precomputed cloud volume
      dset_name: name of cloud volume dataset
      params: parameters to pass to the stitching algorithm
    """
    output_subdir = 'stitched'
    ims_stitch.terastitch(xml_filename, alignment_channel, output_subdir, params)
    stitched_dir = os.path.join(os.path.dirname(xml_filename), output_subdir)
    tiffs = os_lib.glob(os_lib.pathjoin(stitched_dir, '*', '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher')

    # Write output data
    cloud_volume.create_from_dir(stitched_dir, voxel_size_zyx_nm, path, dset_name)


def crop(xml_filename, voxel_size_zyx_nm, path, dset_name, params):
    """Stitch together a round simply by cropping overlap regions and tiling FOVs.

    Args:
      xml_filename: Name of XML filename output by microscrope with image tile information.
      voxel_size_zyx_nm: iterable of z, y, x voxel dimensions in nm
      path: path in which to store the precomputed cloud volume
      dset_name: name of cloud volume dataset
    """
    displacement_x = params['stitching_displacement_x']
    displacement_y = params['stitching_displacement_y']
    displacement_z = params['stitching_displacement_z']

    with open(xml_filename) as xml_file:
        orig_data = xml_file.read()
    data = flip_xml.flip(orig_data)
    file_info_matrix = flip_xml.extract_layout(data, output_data=True)

    # Files referenced below are relative to the directory of xml_filename.
    def fname(filename):
        return os_lib.pathjoin(os_lib.dirname(xml_filename), filename)

    # Assume dtype is the same across all files.
    first_ims_file = fname(file_info_matrix[0, 0]['filename'])
    with h5py.File(first_ims_file, 'r') as h5_file:
        dtype = h5_file['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data'].dtype

    def create_slice(displacement):
        if displacement // 2 > 0:
            # Odd margins are OK.  The (negative) slice stop will be rounded away from zero.
            return slice(displacement // 2, -displacement // 2)
        else:
            return slice(None)

    slice_z = create_slice(displacement_z)
    slice_y = create_slice(displacement_y)
    slice_x = create_slice(displacement_x)
    logging.info('Cropping to z, y, x slices: %s, %s, %s', slice_z, slice_y, slice_x)

    dask_arrays = []
    for row in file_info_matrix:
        dask_row = []
        for info in row:
            filename = fname(info['filename'])
            h5_file = h5py.File(filename, 'r')
            data_czyx = io_lib.read_ims_file_da(h5_file)
            data_czyx = data_czyx[:, slice_z, slice_y, slice_x]
            dask_row.append(data_czyx)
        dask_arrays.append(dask_row)
    data_czyx = da.block(dask_arrays)

    logging.info('Dask has found dataset with shape %s', data_czyx.shape)

    cloud_volume.create_vol(data_czyx.shape, dtype, voxel_size_zyx_nm, path, dset_name)

    pbar = dd.ProgressBar()
    pbar.register()

    cloud_volume.write_vol_da(data_czyx, path)


def extract_dtype(ims_file):
    """Return shape and dtype of data within ims_file."""
    with h5py.File(ims_file, 'r') as h5_file:
        return h5_file['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data'].dtype
