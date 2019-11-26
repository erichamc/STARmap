"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer."""
import logging
import os
import re
import time

import cloudvolume
import numpy as np
from scipy import stats
from skimage.external import tifffile
import tinybrain

from starmap.common import os_lib

DEFAULT_OFFSET_ZYX = (0, 0, 0)
DEFAULT_CHUNK_SIZE_ZYX = (32, 256, 256)
MAX_MIP_DIM = 512
QUANTILE_SAMPLES = 1000 * 1000
COMPRESS = None  # Default is gzip.  Set False for no compression
PARALLEL = 1  # int or bool.  True => num_cpu.  Parallelism on cloud causes shared memory issues and a bus error

RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def tera_order(dir_list):
    try:
        basenames = [os.path.basename(b) for b in dir_list]
        basenames = [b for b in basenames if b != 'mdata.bin']
        basenames = [os.path.splitext(b)[0] for b in basenames]

        def convert(x):
            index = x.find('-')
            if index >= 0:
                x = x[index:]
            return int(x)

        basenames = [b.split('_') for b in basenames]
        basenames = [[convert(p) for p in b] for b in basenames]

        basenames = [(i, b) for i, b in enumerate(basenames)]
        basenames = sorted(basenames, key=lambda x: x[1])

        result = [dir_list[b[0]] for b in basenames]
    except:
        logging.error('Could not correctly order dir_list: %s\n', '\n'.join(dir_list))
        raise
    return result


def create_from_dir(dirname,
                    voxel_size_zyx_nm,
                    output_dir,
                    dataset_name,
                    offset_zyx=DEFAULT_OFFSET_ZYX,
                    chunk_size_zyx=DEFAULT_CHUNK_SIZE_ZYX):
    res_dirs = os_lib.listdir(dirname)
    if len(res_dirs) != 1:
        raise ValueError('Expect exactly 1 resolution directory, got: %s' % res_dirs)
    match = RES_RE.search(res_dirs[0])
    if not match:
        raise ValueError('Could not parse resolution directory: %s' % res_dirs[0])

    num_colors = len(os_lib.glob(os_lib.pathjoin(res_dirs[0], 'CH_*')))
    full_shape_czyx = [num_colors] + [int(e) for e in match.group('z', 'y', 'x')]

    logging.info('Reading Terastitcher tiff files with full_shape_cyxz=%s', full_shape_czyx)

    data = None
    offset = np.zeros((4, ), dtype=np.int)

    for channel in range(num_colors):
        ch_dir = os_lib.pathjoin(res_dirs[0], f'CH_{channel}')

        y_dirs = os_lib.listdir(ch_dir)
        y_dirs = tera_order(y_dirs)
        for y_dir in reversed(y_dirs):
            y_size = None
            x_dirs = os_lib.listdir(y_dir)
            x_dirs = tera_order(x_dirs)
            for x_dir in x_dirs:
                x_size = None
                z_files = os_lib.listdir(x_dir)
                z_files = tera_order(z_files)
                for filename in z_files:
                    tif = tifffile.TiffFile(filename)
                    series = tif.series[0]  # pylint: disable=unsubscriptable-object
                    shape = series.shape

                    if x_size is None:
                        x_size = shape[2]
                    else:
                        assert x_size == shape[2]

                    if y_size is None:
                        y_size = shape[1]
                    else:
                        assert y_size == shape[1]

                    if data is None:
                        data = np.zeros(full_shape_czyx, dtype=series.dtype)

                    shape_expanded = [1] + list(shape)  # Add color dimension
                    ranges = zip(offset, offset + shape_expanded)
                    slices = tuple(map(lambda x: slice(*x), ranges))

                    logging.info('File, shape = %s %s %s %s', filename, shape, offset, slices)

                    data[slices] = tif.asarray()

                    offset[1] += shape[0]

                offset[1] = 0
                offset[3] += x_size

            offset[3] = 0
            offset[2] += y_size

        offset[2] = 0
        offset[0] += 1  # channel
    return create(data, voxel_size_zyx_nm, output_dir, dataset_name, offset_zyx, chunk_size_zyx)


def create_single_channel(raw_data_zyx,
                          voxel_size_zyx_nm,
                          output_dir,
                          dataset_name,
                          offset_zyx=DEFAULT_OFFSET_ZYX,
                          chunk_size_zyx=DEFAULT_CHUNK_SIZE_ZYX):
    raw_data_czyx = np.expand_dims(raw_data_zyx, axis=0)
    return create(raw_data_czyx, voxel_size_zyx_nm, output_dir, dataset_name, offset_zyx, chunk_size_zyx)


def create(raw_data_czyx,
           voxel_size_zyx_nm,
           output_dir,
           dataset_name,
           offset_zyx=DEFAULT_OFFSET_ZYX,
           chunk_size_zyx=DEFAULT_CHUNK_SIZE_ZYX):
    """Convert a 4-d (c, z, y, x) array into Cloud-Volume format."""
    if len(raw_data_czyx.shape) != 4:
        raise ValueError('Expected shape 4-d cloud volume data, got: %s' % (raw_data_czyx.shape, ))
    if len(voxel_size_zyx_nm) != 3:
        raise ValueError('Expected 3-d voxel sizes, got: %s' % voxel_size_zyx_nm)

    # Quantiles every 0.05 for each color channel.  It is more efficient to do this
    # before swapping axes order.
    q_list = np.linspace(0, 1, 21)
    samples = [np.random.choice(c.ravel(), QUANTILE_SAMPLES) for c in raw_data_czyx]
    # Transpose to arrive at same format as normal quantile call
    quantiles = np.array([np.quantile(s, q_list) for s in samples]).T
    _, sigma_clip_lo, sigma_clip_hi = stats.sigmaclip(samples)

    # Swap axes.  Cloud volume expects x, y, z, c
    logging.info('Transposing data')
    raw_data = np.transpose(raw_data_czyx)
    voxel_size_nm = np.flip(voxel_size_zyx_nm).astype(np.int)
    offset = np.flip(offset_zyx)
    chunk_size = np.flip(chunk_size_zyx)

    logging.info('Storing cloud-volume with x, y, z, c shape: %s', raw_data.shape)
    logging.info('Storing cloud-volume with x, y, z voxel sizes (nm): %s', voxel_size_nm)
    logging.info('Storing cloud-volume with x, y, z offset: %s', offset)
    logging.info('Storing cloud-volume with x, y, z chunk size: %s', chunk_size)

    max_mip_scale_factor = np.max(raw_data.shape[:3]) / MAX_MIP_DIM
    max_mip = np.log2(max_mip_scale_factor)
    if max_mip <= 0:
        max_mip = 0
    else:
        max_mip = np.ceil(max_mip).astype(np.int)

    info = cloudvolume.CloudVolume.create_new_info(
        num_channels=raw_data.shape[3],
        layer_type='image',
        data_type=raw_data.dtype.name,
        encoding='raw',  # raw, jpeg, compressed_segmentation, fpzip, kempressed
        resolution=voxel_size_nm,  # nanometers
        voxel_offset=offset,
        chunk_size=chunk_size,
        volume_size=raw_data.shape[:3],
        max_mip=max_mip,
    )
    info['quantiles'] = quantiles.tolist()
    info['sigma_clip'] = [sigma_clip_lo, sigma_clip_hi]

    if output_dir.startswith('/'):
        output_dir = f'file://{output_dir}'

    vol = cloudvolume.CloudVolume(output_dir, info=info, compress=COMPRESS, progress=False, parallel=PARALLEL)
    # pylint: disable=no-member
    vol.commit_info()
    vol.provenance.processing.append({
        'dataset_name': dataset_name,
        'method': 'starmap.common.cloud_volume.create',
        'date': time.strftime('%Y-%m-%d %H:%M:%s %Z')
    })
    vol.commit_provenance()
    logging.info('Storing original resolution: %s', raw_data.shape)
    vol[()] = raw_data  # pylint: disable=unsupported-assignment-operation

    if max_mip:
        logging.info('Downsampling %d times', max_mip)
        downsamples = tinybrain.downsample_with_averaging(raw_data, (2, 2, 1, 1), num_mips=max_mip)
        for mip, downsample in enumerate(downsamples):
            vol = cloudvolume.CloudVolume(output_dir, mip=mip + 1, compress=COMPRESS, progress=False, parallel=PARALLEL)
            logging.info('Storing downsampled resolution: %s', downsample.shape)
            vol[()] = downsample  # pylint: disable=unsupported-assignment-operation

    return vol


def read_multiround_data(path_list):
    data_list = []
    resolution = None
    for path in path_list:
        data, resolution = read_from_path(path)
        data_list.append(data)
    return np.stack(data_list), resolution


def read_from_path(cloud_volume_path, mip=0):
    """Open a cloud volume and download data entire volume into zyx format."""
    if not cloud_volume_path.startswith('gs://'):
        cloud_volume_path = f'file://{cloud_volume_path}'
    logging.info('Reading %s', cloud_volume_path)

    vol_xyzc = cloudvolume.CloudVolume(cloud_volume_path, mip=mip, progress=False, parallel=PARALLEL)
    resolution_xyz = vol_xyzc.info['scales'][mip]['resolution']  # pylint: disable=no-member

    data_czyx = np.transpose(vol_xyzc[()])  # pylint: disable=unsubscriptable-object
    resolution_zyx = np.flip(resolution_xyz)

    logging.info('Reading complete with shape %s and resolution %s', data_czyx.shape, resolution_zyx)
    return data_czyx, resolution_zyx


def read_channel_from_path(cloud_volume_path, channel, mip=0):
    """Open a cloud volume and download data for one channel into zyx format."""
    if not cloud_volume_path.startswith('gs://'):
        cloud_volume_path = f'file://{cloud_volume_path}'
    logging.info('Reading channel %d from %s', channel, cloud_volume_path)

    vol_xyzc = cloudvolume.CloudVolume(cloud_volume_path, mip=mip, progress=False, parallel=PARALLEL)
    resolution_xyz = vol_xyzc.info['scales'][mip]['resolution']  # pylint: disable=no-member

    # Remove length=1 channel dimension  (slicing on cloud volumes leaves all dims!)
    data_xyz = vol_xyzc[:, :, :, channel]  # pylint: disable=unsubscriptable-object
    data_xyz = np.squeeze(data_xyz, axis=3)

    data_zyx = np.transpose(data_xyz)
    resolution_zyx = np.flip(resolution_xyz)
    logging.info('Reading complete with shape %s and resolution=%s', data_zyx.shape, resolution_zyx)

    return data_zyx, resolution_zyx
