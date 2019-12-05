"""Module for converting STARmap images into Cloud Volumes for viewing in Neuroglancer.

This methods have been created ad-hoc and could use some consolidation and de-duplication.
"""
import logging
import os
import re
import time

import cloudvolume
import dask.array as da
import numpy as np
import tinybrain
from scipy import stats
from skimage import transform
from skimage.external import tifffile

from starmap.common import os_lib

DEFAULT_OFFSET_ZYX = (0, 0, 0)
DEFAULT_CHUNK_SIZE_ZYX = (32, 256, 256)
MAX_MIP_DIM = 512
QUANTILE_SAMPLES = 100 * 1000
COMPRESS = None  # Default is gzip.  Set False for no compression
PARALLEL = 1  # int or bool.  True => num_cpu.  Parallelism on cloud causes shared memory issues and a bus error

RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def tera_order(dir_list):
    """Order a directory level created by terastitcher in increasing order for stacking.

    TIFF output from terastitcher creates nested y/x/z directories, with ranges of 6-digit numbers
    to indicate what datta is in a directory.
    """
    try:
        basenames = [os.path.basename(b) for b in dir_list]
        basenames = [b for b in basenames if b != 'mdata.bin']
        basenames = [os.path.splitext(b)[0] for b in basenames]

        def tera_str2int(val):
            index = val.find('-')
            if index >= 0:
                val = val[index:]
            return int(val)

        basenames = [b.split('_') for b in basenames]
        basenames = [[tera_str2int(p) for p in b] for b in basenames]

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


def create_vol(shape_czyx,
               dtype,
               voxel_size_zyx_nm,
               output_dir,
               dataset_name,
               offset_zyx=DEFAULT_OFFSET_ZYX,
               chunk_size_zyx=DEFAULT_CHUNK_SIZE_ZYX):
    if len(shape_czyx) != 4:
        raise ValueError('Expected shape 4-d cloud volume data, got: %s' % shape_czyx)
    if len(voxel_size_zyx_nm) != 3:
        raise ValueError('Expected 3-d voxel sizes, got: %s' % voxel_size_zyx_nm)

    max_mip_scale_factor = np.max(shape_czyx[2:]) / MAX_MIP_DIM
    max_mip = np.log2(max_mip_scale_factor)
    if max_mip <= 0:
        max_mip = 0
    else:
        max_mip = np.floor(max_mip).astype(np.int)

    if output_dir.startswith('/'):
        output_dir = f'file://{output_dir}'

    logging.info('Creating cloud volume info with czyx shape: %s', shape_czyx)
    info = cloudvolume.CloudVolume.create_new_info(
        num_channels=shape_czyx[0],
        layer_type='image',
        data_type=dtype.name,
        encoding='raw',  # raw, jpeg, compressed_segmentation, fpzip, kempressed
        resolution=np.flip(voxel_size_zyx_nm),  # nanometers
        voxel_offset=np.flip(offset_zyx),
        chunk_size=np.flip(chunk_size_zyx),
        volume_size=np.flip(shape_czyx[1:]),
        max_mip=max_mip,
    )
    vol = cloudvolume.CloudVolume(output_dir, info=info, compress=COMPRESS, progress=False, parallel=PARALLEL)
    # pylint: disable=no-member
    vol.commit_info()
    vol.provenance.processing.append({
        'dataset_name': dataset_name,
        'method': 'starmap.common.cloud_volume.create_vol',
        'date': time.strftime('%Y-%m-%d %H:%M:%s %Z')
    })
    vol.commit_provenance()


def write_vol(data_czyx, y_offset, x_offset, path):
    """Write data, including downsamples, to a slice of the volume at path.

    NOTE: If downsampling encounters and odd number of pixels, there will be gaps in the downsampled data.
    NOTE: May perform non-aligned writes, so path should only be written by one thread or process.
    """

    if path.startswith('/'):
        path = f'file://{path}'

    data_xyzc = np.transpose(data_czyx)

    vol = cloudvolume.CloudVolume(path,
                                  mip=0,
                                  fill_missing=True,
                                  compress=COMPRESS,
                                  progress=False,
                                  parallel=PARALLEL,
                                  non_aligned_writes=True)
    x_slice = slice(x_offset, x_offset + data_xyzc.shape[0])
    y_slice = slice(y_offset, y_offset + data_xyzc.shape[1])
    logging.info('Writing cloud volume:\nxyzc shape: %s\nx_slice: %s\ny_slice: %s', data_xyzc.shape, x_slice, y_slice)
    vol[x_slice, y_slice, :, :] = data_xyzc  # pylint: disable=unsupported-assignment-operation

    max_mip = 0  #len(vol.info['scales']) - 1  # pylint: disable=no-member

    if max_mip > 0:
        logging.info('Downsampling %d times', max_mip)
        downsamples = tinybrain.downsample_with_averaging(data_xyzc, (2, 2, 1, 1), num_mips=max_mip)
        for mip, downsample in enumerate(downsamples):
            vol = cloudvolume.CloudVolume(path,
                                          mip=mip + 1,
                                          fill_missing=True,
                                          compress=COMPRESS,
                                          progress=False,
                                          parallel=PARALLEL,
                                          non_aligned_writes=True)

            def div2rnd(value):
                """Divide by 2, rounding up if value is odd."""
                if value % 2 == 1:
                    return 1 + (value // 2)
                return value // 2

            x_start = div2rnd(x_slice.start)
            y_start = div2rnd(y_slice.start)
            x_slice = slice(x_start, x_start + downsample.shape[0])
            y_slice = slice(y_start, y_start + downsample.shape[1])
            logging.info('Writing cloud volume:\nxyzc shape: %s\nx_slice: %s\ny_slice: %s', downsample.shape, x_slice,
                         y_slice)
            vol[x_slice, y_slice, :, :] = downsample  # pylint: disable=unsupported-assignment-operation


def write_vol_da(data_czyx, path):
    """Write data, including downsamples, to a slice of the volume at path.

    NOTE: If downsampling encounters and odd number of pixels, there will be gaps in the downsampled data.
    """

    if path.startswith('/'):
        path = f'file://{path}'

    logging.info('Sampling data for setting neuroglancer display parameters')

    # Quantiles every 5% for each color channel.
    q_list = np.linspace(0, 100, 21)

    # Use dask for sampling.
    channel_samples = da.stack(da.random.choice(channel.ravel(), QUANTILE_SAMPLES) for channel in data_czyx)

    # Dask cannot do percentiles on multi-dim arrays nor can it do sigma clipping, so we just drop into numpy here.
    # quantiles = da.percentile(channel_samples, q_list, axis=1).compute()  # axis not supported in dask
    channel_samples = channel_samples.compute()

    quantiles = np.percentile(channel_samples, q_list, axis=1)
    sigma_clip = np.stack([stats.sigmaclip(samples)[1:] for samples in channel_samples]).T

    vol = cloudvolume.CloudVolume(
        path,
        mip=0,
        compress=COMPRESS,
        progress=False,
        parallel=PARALLEL,
    )
    # pylint: disable=no-member
    vol.info['quantiles'] = quantiles.tolist()
    vol.info['sigma_clip'] = sigma_clip.tolist()
    vol.commit_info()
    vol.provenance.processing.append({
        'stats_method': 'starmap.common.cloud_volume.write_vol_data',
        'stats_date': time.strftime('%Y-%m-%d %H:%M:%s %Z')
    })
    vol.commit_provenance()

    def write_block(chunk, block_info):
        location = block_info[None]['array-location']
        slices = []
        for loc, size in zip(location, chunk.shape):
            slices.append(slice(loc[0], loc[0] + size))
        try:
            vol[tuple(slices)] = chunk  # pylint: disable=unsupported-assignment-operation
        except:
            logging.info('Failed writing slices=%s with chunk shape=%s', slices, chunk.shape)
            raise
        return np.full((1, 1, 1, 1), 0)  # No return value neeed.  Return dummmy value.

    data_xyzc = da.transpose(data_czyx)

    # Rechunk all channels together, as `cloudvolume` does not allow chunking
    # along that dimension.  The rest of the parameters are set at a reasonable
    # power-of-2 level for workable in-memory size.
    # For a handful of channels on a 16-bit microscope, this is GB range.
    data_xyzc = data_xyzc.rechunk((1024, 1024, 128, data_czyx.shape[3]))

    logging.info('Starting cloud volume block writing with xyzc chunking: %s', data_xyzc.chunks)

    data_xyzc.map_blocks(write_block, dtype=data_xyzc.dtype).compute(num_workers=8)
    max_mip = len(vol.info['scales']) - 1
    if max_mip:
        write_vol_da_mip(data_xyzc, path, max_mip)


def write_vol_da_mip(data_xyzc, path, max_mip):
    logging.info('Downsampling %d times', max_mip)
    for mip in range(1, max_mip + 1):

        scale = 2**mip
        factor = (scale, scale, 1, 1)
        logging.info('Working on mip %d with downscale xyzc factor=%s', mip, factor)

        chunks = list(data_xyzc.chunksize)
        for index in [0, 1]:
            extra = chunks[index] % scale
            chunks[index] = (chunks[index] + extra) // scale

        def downsample_block(chunk):
            return transform.downscale_local_mean(chunk, factor).astype(chunk.dtype)

        downsample = data_xyzc.map_blocks(downsample_block, chunks=chunks).rechunk(data_xyzc.chunksize)

        vol = cloudvolume.CloudVolume(path, mip=mip, compress=COMPRESS, progress=False, parallel=PARALLEL)

        # TODO: Combine this with write_block above
        def write_block(chunk, block_info):
            location = block_info[None]['array-location']
            slices = []
            for loc, size in zip(location, chunk.shape):
                slices.append(slice(loc[0], loc[0] + size))
            vol[tuple(slices)] = chunk  # pylint: disable=unsupported-assignment-operation
            return np.full((1, 1, 1, 1), 0)  # No return value neeed.  Return dummmy value.

        downsample.map_blocks(write_block, dtype=downsample.dtype).compute(num_workers=8)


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
