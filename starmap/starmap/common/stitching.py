"""Library for running methods to stitch tiles of images."""
import logging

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
        crop_da(xml_filename, voxel_size_zyx_nm, path, dset_name)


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
    stitched_dir = ims_stitch.terastitch(xml_filename, alignment_channel, params)
    tiffs = os_lib.glob(os_lib.pathjoin(stitched_dir, '*', '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher')

    # Write output data
    cloud_volume.create_from_dir(stitched_dir, voxel_size_zyx_nm, path, dset_name)


def crop(xml_filename, voxel_size_zyx_nm, path, dset_name):
    """Stitch together a round simply by cropping overlap regions and tiling FOVs.

    Args:
      xml_filename: Name of XML filename output by microscrope with image tile information.
      voxel_size_zyx_nm: iterable of z, y, x voxel dimensions in nm
      path: path in which to store the precomputed cloud volume
      dset_name: name of cloud volume dataset
    """
    with open(xml_filename) as xml_file:
        orig_data = xml_file.read()
    data = flip_xml.flip(orig_data)
    file_info_matrix = flip_xml.extract_layout(data, output_data=True)

    # Files referenced below are relative to the directory of xml_filename.
    def fname(filename):
        return os_lib.pathjoin(os_lib.dirname(xml_filename), filename)

    first_ims_file = fname(file_info_matrix[0, 0]['filename'])
    file_shape, dtype = extract_info(first_ims_file)  # Assume all files have same shape and dtype

    # Usually, the max extent is in the bottom-right fov, but just in case
    # that fov was not imaged, check all images.
    x_max = 0
    y_max = 0
    for info in file_info_matrix.ravel():
        x_max = max(x_max, info['x_offset'] + file_shape[2])
        y_max = max(y_max, info['y_offset'] + file_shape[3])
    shape_czyx = (file_shape[0], file_shape[1], y_max, x_max)

    cloud_volume.create_vol(shape_czyx, dtype, voxel_size_zyx_nm, path, dset_name)

    for info in file_info_matrix.ravel():
        filename = fname(info['filename'])
        with h5py.File(filename, 'r') as h5_file:
            data_czyx = io_lib.read_ims_file_da(h5_file).compute()
            cloud_volume.write_vol(data_czyx, info['y_offset'], info['x_offset'], path)


def crop_da(xml_filename, voxel_size_zyx_nm, path, dset_name):
    """Stitch together a round simply by cropping overlap regions and tiling FOVs.

    Args:
      xml_filename: Name of XML filename output by microscrope with image tile information.
      voxel_size_zyx_nm: iterable of z, y, x voxel dimensions in nm
      path: path in which to store the precomputed cloud volume
      dset_name: name of cloud volume dataset
    """
    with open(xml_filename) as xml_file:
        orig_data = xml_file.read()
    data = flip_xml.flip(orig_data)
    file_info_matrix = flip_xml.extract_layout(data, output_data=True)

    # Files referenced below are relative to the directory of xml_filename.
    def fname(filename):
        return os_lib.pathjoin(os_lib.dirname(xml_filename), filename)

    first_ims_file = fname(file_info_matrix[0, 0]['filename'])
    file_shape, dtype = extract_info(first_ims_file)  # Assume all files have same shape and dtype

    # Assume tile-to-tile offsets are all identical.  Get them from the first tile's neigbor.
    y_stride = file_info_matrix[1, 1]['y_offset']
    x_stride = file_info_matrix[1, 1]['x_offset']

    y_margin_fudge = 2.25
    x_margin_fudge = 2.25

    y_margin = int(y_margin_fudge * (file_shape[2] - y_stride))
    x_margin = int(x_margin_fudge * (file_shape[3] - x_stride))

    # Odd margins are OK.  The (negative) slice stop will be rounded away from zero.
    y_slice = slice(y_margin // 2, -y_margin // 2)
    x_slice = slice(x_margin // 2, -x_margin // 2)
    logging.info('Cropping to y, x slices: %s, %s', y_slice, x_slice)

    dask_arrays = []
    for row in file_info_matrix:
        dask_row = []
        for info in row:
            filename = fname(info['filename'])
            h5_file = h5py.File(filename, 'r')
            data_czyx = io_lib.read_ims_file_da(h5_file)
            data_czyx = data_czyx[:, :, y_slice, x_slice]
            dask_row.append(data_czyx)
        dask_arrays.append(dask_row)
    data_czyx = da.block(dask_arrays)

    logging.info('Dask has found dataset with shape %s', data_czyx.shape)

    cloud_volume.create_vol(data_czyx.shape, dtype, voxel_size_zyx_nm, path, dset_name)

    pbar = dd.ProgressBar()
    pbar.register()

    cloud_volume.write_vol_da(data_czyx, path)


def extract_info(ims_file):
    """Return shape and dtype of data within ims_file."""
    with h5py.File(ims_file, 'r') as h5_file:
        num_channels = 0
        while True:
            name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {num_channels}/Data'
            try:
                img = h5_file[name]
            except KeyError:
                break
            num_channels += 1
        z_max, y_max, x_max = io_lib.get_shape_zyx(h5_file)
        full_shape = tuple([num_channels, z_max, y_max, x_max])
        logging.info('Read file info with czyx shape: %s', full_shape)
        return full_shape, img.dtype
