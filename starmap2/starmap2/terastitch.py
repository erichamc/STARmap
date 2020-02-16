"""Library orchestrating StarMap terastitcher usage."""

import contextlib
import os
import re
import subprocess
import tempfile

import dask
import dask.array as da
from distributed.worker import logger
import h5py
import imageio
import numpy as np
from skimage.io import imread

from . import terastitcher_xml
from . import io
from . import raw_data
from . import storage

# Regex to parse directory created by terastitcher.  It contains the y, x, z resolutions, in that order.
# Example: RES(4096x2048x32)
RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def stitch_dataset(data_dir,
                   dataset,
                   round_dct,
                   stitch_channels_dct,
                   tiff_shape,
                   num_threads_convert,
                   debug=False,
                   force_remote=False):
    """Stitch fov tiles for all rounds of a dataset.

    Args:
      data_dir: Root directory of data storage.
      dataset: Name of dataset being stitched.
      round_dct: Dictionary of round number to the name of round.
      stitch_channels_dct: Map from rnd to channel to use for tile cross-correlation.  Channel is an integer,
                           or 'all' to merge all available channels.
      tiff_shape: Shape of intermediate TIFF files created by terastitcher.
      num_threads_convert: Number of threads terastitcher should use to convert IMS files to TIFF files during
                           final step of stitching.  This is a mostly I/O-bound operation, so this number should
                           be low when using spinning disks to avoid read-write head thrashing.
      debug: Debug mode does not delete data from remote workers.  Useful for remote development.
      force_remote: Force the remote pathway to run, even locally (i.e. gsutil data to/from worker tmpdir)
    """
    r_keys = set(round_dct.keys())
    sc_keys = set(stitch_channels_dct.keys())
    if r_keys != sc_keys:
        raise ValueError('round_dct keys (%s) and stitch_channels_dct keys (%s) are not the same' % r_keys, sc_keys)

    tasks = {}
    for rnd, round_name in round_dct.items():
        stitch_channel = stitch_channels_dct[rnd]
        tasks[rnd] = stitch_round(data_dir, dataset, rnd, round_name, stitch_channel, tiff_shape, num_threads_convert,
                                  debug, force_remote)
    return tasks


def stitch_round(data_dir,
                 dataset,
                 rnd,
                 round_name,
                 stitch_channel,
                 tiff_shape,
                 num_threads_convert,
                 debug=False,
                 force_remote=False):
    run_remote = force_remote or not io.is_local(data_dir)
    stitch_fn = stitch_round_remote if run_remote else stitch_round_local
    return dask.delayed(stitch_fn)(data_dir, dataset, rnd, round_name, stitch_channel, tiff_shape, num_threads_convert,
                                   debug)


def stitch_round_local(data_dir, dataset, rnd, round_name, stitch_channel, tiff_shape, num_threads_convert,
                       unused_debug):
    """Stitch a round of data on machine housing the data."""
    logger.info('Stitching dataset %s, round=%s', dataset, rnd)
    dirname_dataset = raw_data.dataset_prefix(data_dir, dataset)
    dirname_stitched_solve = storage.dataset_path(data_dir, dataset, 'stitched_solve', rnd=rnd)
    dirname_stitched_tiff = storage.dataset_path(data_dir, dataset, 'stitched_tiff', rnd=rnd)

    resolution, dtype = stitch_common(dirname_dataset, dirname_stitched_solve, dirname_stitched_tiff, round_name,
                                      stitch_channel, tiff_shape, num_threads_convert)
    return {'resolution': resolution, 'dtype': dtype}


def stitch_round_remote(data_dir, dataset, rnd, round_name, stitch_channel, tiff_shape, num_threads_convert, debug):
    """Stitch a round of data on a remote worker.

    Copies data to local disk and performs stitch operations locally.  Final data products are copied
    back to remote filesystem.
    """
    round_prefix = raw_data.round_prefix(data_dir, dataset, round_name)
    transfers = [f for f in io.glob(round_prefix + '*') if 'Fusion' not in f]

    with dir_context(basedir='/workdir', cleanup=not debug) as workdir:
        dirname_raw = io.join(workdir, 'raw')

        io.makedirs(dirname_raw)
        cmd = ['gsutil', '-mq', 'cp'] + list(transfers) + [dirname_raw]
        for output_line in execute(cmd):
            logger.info(output_line)

        dirname_stitched_solve = io.join(workdir, 'stitched_solve')
        dirname_stitched_tiff = io.join(workdir, 'stitched_tiff')
        resolution, dtype = stitch_common(dirname_raw, dirname_stitched_solve, dirname_stitched_tiff, round_name,
                                          stitch_channel, tiff_shape, num_threads_convert)

        dirname_stitched_solve_remote = storage.dataset_path(data_dir, dataset, 'stitched_solve', rnd=rnd)
        io.makedirs(dirname_stitched_solve_remote)
        glob_xml_solve = io.join(dirname_stitched_solve, '*.xml')
        cmd = ['gsutil', '-mq', 'cp', glob_xml_solve, dirname_stitched_solve_remote]
        for output_line in execute(cmd):
            logger.info(output_line)

        dirname_res_dirs = io.join(dirname_stitched_tiff, 'RES*')
        # Need slash at end so that gsutil recognizes it as a directory and nests the RES dir within that directory.
        dirname_stitched_tiff_remote = storage.dataset_path(data_dir, dataset, 'stitched_tiff', rnd=rnd) + '/'
        io.makedirs(dirname_stitched_tiff_remote)
        cmd = ['gsutil', '-m', 'cp', '-r', dirname_res_dirs, dirname_stitched_tiff_remote]
        for output_line in execute(cmd):
            logger.info(output_line)

    return {'resolution': resolution, 'dtype': dtype}


def dir_context(basedir, cleanup=True):
    """Creates a temporary directory.  Used for remote workers, which keep temp copies of data during work."""
    io.makedirs(basedir, exist_ok=True)
    if cleanup:
        return tempfile.TemporaryDirectory(dir=basedir)  # Yields a directory that will be deleted on leaving context.
    dtemp = tempfile.mkdtemp(dir=basedir)  # Creates directory.
    return contextlib.nullcontext(dtemp)  # Yields the passed-in argument - no cleanup.


def stitch_common(dirname_dataset, dirname_solve, dirname_tiff, round_name, stitch_channel, tiff_shape,
                  num_threads_convert):
    """Common code for running terastitcher over IMS dataset on local disk.

    Args:
      dirname_dataset: Input directory containing raw IMS data.
      dirname_solve: Output directroy to store XML files from terastitcher solution.  This directory will
                     also contain merged-channel IMS files if `stitch_channel` is 'all'.
      dirname_tiff: Output directory for TIFF stacks of final terastitcher output.
      round_name: Prefix of IMS files for given round of data.
      stitch_channel: Channel to use for tile cross-correlation.  integer, or 'all' to merge all available channels.
      tiff_shape: Shape of intermediate TIFF files created by terastitcher.
      num_threads_convert: Number of threads terastitcher should use to convert IMS files to TIFF files during
                           final step of stitching.  This is a mostly I/O-bound operation, so this number should
                           be low when using spinning disks to avoid read-write head thrashing.

    Returns:
      dask.Array based on the underlying TIFF stack generated by terastitcher
    """
    round_prefix = io.join(dirname_dataset, round_name)
    xml_raw = io.fopen(round_prefix + '.xml', 'r').read()

    # IMPORTANT: corrects XML file written by microscope, which has the FOV's flipped compared to what
    # terastitcher requires.
    xml_flipped = terastitcher_xml.flip(xml_raw)
    if stitch_channel == 'all':
        # Each FOV is merged across channels, with new data present in dirname_solve
        xml_flipped = terastitcher_xml.update_dir(xml_flipped, dirname_solve)
        merge_channels_round(round_prefix, dirname_solve, num_threads_convert)
        solve_channel = 0
        mdata_bin = io.join(dirname_solve, 'mdata.bin')
    else:
        # Terastitcher will operate on original data files.
        xml_flipped = terastitcher_xml.update_dir(xml_flipped, dirname_dataset)
        solve_channel = stitch_channel
        mdata_bin = io.join(dirname_dataset, 'mdata.bin')

    if io.exists(mdata_bin):
        io.remove(mdata_bin)

    def write_xml(dirname, data):
        """Helper method to write xml for the given round in a specific directory."""
        io.makedirs(dirname, exist_ok=True)
        fname = io.join(dirname, round_name + '.xml')
        with io.fopen(fname, 'w') as fout:
            fout.write(data)
        return fname

    # Retreive FusionStitcher's guess at the stitching parameters.
    fname_xml = write_xml(dirname_solve, xml_flipped)
    alignment_params = raw_data.stitch_metadata(round_prefix)

    # Run first 5 steps of terastitcher pipeline, to generate final solution.
    # Does not create stitched image.
    fname_xml_stitched_solve = solve(fname_xml, alignment_params, solve_channel)

    resolution, _, num_channels, dtype = raw_data.ims_metadata(round_prefix)
    if stitch_channel == 'all':
        xml_stitched_solve = io.fopen(fname_xml_stitched_solve, 'r').read()
        xml_stitched_tiff = terastitcher_xml.update_dir(xml_stitched_solve, dirname_dataset)
        xml_stitched_tiff = terastitcher_xml.update_channels(xml_stitched_tiff, num_channels)
        fname_xml_convert = write_xml(dirname_tiff, xml_stitched_tiff)
    else:
        fname_xml_convert = fname_xml_stitched_solve

    # Run final step of terastitcher pipeline, which uses the found solution to
    # create final, stitched image.
    convert(fname_xml_convert, dirname_tiff, tiff_shape, num_threads_convert)
    return resolution, dtype


def merge_channels_round(round_prefix, output_dir, num_threads_convert):
    io.makedirs(output_dir, exist_ok=False)
    pattern = round_prefix + '_F*.ims'
    src_files = [f for f in io.glob(pattern) if 'Fusion' not in f]
    tasks = []
    for src_file in src_files:
        dst_file = io.join(output_dir, io.basename(src_file))
        logger.info('Merging %s', src_file)
        tasks.append(dask.delayed(convert_file)(src_file, dst_file))
    dask.compute(tasks, scheduler='processes', num_workers=num_threads_convert)


def convert_file(src_file, dst_file):
    with h5py.File(src_file, 'r') as src, h5py.File(dst_file, 'w') as dst:
        merge_channels(src, dst)


def merge_channels(src, dst):
    src.copy('DataSetInfo', dst)
    src.copy('DataSetTimes', dst)

    dst.create_group('DataSet/ResolutionLevel 0/TimePoint 0/Channel 0')
    src.copy('DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data',
             dst['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0'])

    for dim in ['X', 'Y', 'Z']:
        name = 'ImageSize' + dim
        data = src['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0'].attrs[name]
        dst['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0'].attrs.create(name, data)

    arr = [src['DataSet/ResolutionLevel 0/TimePoint 0/Channel %d/Data' % chn] for chn in range(4)]
    result = np.maximum.reduce(arr)  # pylint: disable=no-member
    dst['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data'][...] = result


def solve(fname_xml, alignment_params, stitch_channel):
    logger.info('Running terastitcher:\nxml: %s\nalignment_params: %s\nstitch_channel: %s', fname_xml, alignment_params,
                stitch_channel)
    alignment_params = ' '.join('--s%s=%s' % (flag, alignment_params[axis])
                                for flag, axis in [('H', 'x'), ('V', 'y'), ('D', 'z')])
    cmd = ['stitch_solve.sh', fname_xml, alignment_params, str(stitch_channel)]
    output_line = None
    for output_line in execute(cmd):
        logger.info(output_line)
    fname_solution = output_line.strip()
    return fname_solution


def convert(fname_xml, dirname_tiff, tiff_shape, num_threads):
    # The converter runs in parallel and uses one thread as the master thread.
    # Need to add 1 to num_threads so that the converter spawn num_threads worker
    # threads, in addition to the master thread.
    cmd = [
        'stitch_convert.sh', fname_xml, dirname_tiff,
        str(num_threads + 1),
        str(tiff_shape[0]),
        str(tiff_shape[1]),
        str(tiff_shape[2])
    ]
    for output_line in execute(cmd):
        logger.info(output_line)

    # Output file format is RES<resolution>/CH_<channel>/<y>/<y>_<x>/<y>_<x>_<z>.tiff
    tiffs = io.glob(io.join(dirname_tiff, '*', '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher')


def convert_dataset(data_dir, dataset, tiff_shape, metadata_dct, zarr_tile_size, zarr_downsamples):
    rnds = storage.get_rounds(data_dir, dataset, 'stitched_tiff')
    tasks = {}
    for rnd in rnds:
        resolution = metadata_dct[rnd]['resolution']
        dtype = metadata_dct[rnd]['dtype']
        task = convert_round(data_dir, dataset, rnd, tiff_shape, resolution, dtype, zarr_tile_size, zarr_downsamples)
        tasks[rnd] = task
    return tasks


def convert_round(data_dir, dataset, rnd, tiff_shape, resolution, dtype, zarr_tile_size, zarr_downsamples):
    dirname_tiff = storage.dataset_path(data_dir, dataset, 'stitched_tiff', rnd)
    arr = terastitch_data(dirname_tiff, tiff_shape, dtype)
    return storage.write_round_zarr_n5(arr, resolution, data_dir, dataset, 'stitched', rnd, zarr_tile_size,
                                       zarr_downsamples)


# TODO: Get shape and dtype directly from files, rather than passing in expected values.
def terastitch_data(dirname_tiff, fixed_shape, dtype):
    """Create dask.Array backed by terastitcher tiff files.

    The walking of the directory tree was empirically deduced by examination of data.

    Args:
      dirname_tiff: Directory containing hierarchy of tiff files output by terastitcher.
      tiff_shape: (z,y,x) Shape of tiff files.
      dtype: Type of data stored in tiff files.
    """
    res_dirs = [f for f in io.listdir(dirname_tiff) if f.startswith('RES(')]
    if len(res_dirs) != 1:
        raise ValueError('Expect exactly 1 resolution directory, got: %s' % res_dirs)
    res_dir = res_dirs[0]
    match = RES_RE.search(res_dir)
    if not match:
        raise ValueError('Could not parse resolution directory: %s' % res_dir)
    full_shape_zyx = np.array(match.group('z', 'y', 'x'), dtype=np.int)

    num_channels = len(io.glob(io.join(dirname_tiff, res_dir, 'CH_*')))
    logger.info('Reading Terastitcher tiff files with full_shape_zyx=%s and num_colors=%s', full_shape_zyx,
                num_channels)

    remainders = full_shape_zyx % fixed_shape

    ch_arrays = []
    curr_shape = list(fixed_shape)

    for channel in range(num_channels):
        ch_dir = io.join(dirname_tiff, res_dir, f'CH_{channel}')
        y_dirs = [io.join(ch_dir, f) for f in io.listdir(ch_dir) if f != 'mdata.bin']
        y_dirs = list(reversed(terastitcher_order(y_dirs)))  # Not sure why we need to reverse
        y_arrays = []
        for y_index, y_dir in enumerate(y_dirs):
            is_y_last = y_index == len(y_dirs) - 1
            curr_shape[1] = remainders[1] if (is_y_last and remainders[1]) else fixed_shape[1]
            x_dirs = [io.join(y_dir, f) for f in io.listdir(y_dir)]
            x_dirs = terastitcher_order(x_dirs)
            x_arrays = []
            for x_index, x_dir in enumerate(x_dirs):
                is_x_last = (x_index == len(x_dirs) - 1)
                curr_shape[2] = remainders[2] if (is_x_last and remainders[2]) else fixed_shape[2]
                z_files = [io.join(x_dir, f) for f in io.listdir(x_dir)]
                z_files = terastitcher_order(z_files)
                z_arrays = []
                for z_index, filename in enumerate(z_files):
                    is_z_last = (z_index == len(z_files) - 1)
                    curr_shape[0] = remainders[0] if (is_z_last and remainders[0]) else fixed_shape[0]
                    logger.debug('Expecting shape=%s from filename=%s', curr_shape, filename)
                    delayed_image = dask.delayed(read_tiff)(filename)
                    z_arrays.append(da.from_delayed(delayed_image, dtype=dtype, shape=curr_shape))
                x_arrays.append(da.concatenate(z_arrays, axis=0))
            y_arrays.append(da.concatenate(x_arrays, axis=2))
        ch_arrays.append(da.concatenate(y_arrays, axis=1))
    return da.stack(ch_arrays)


def read_tiff(path):
    if io.is_gcs(path):
        try:
            img_bytes = io.gcs().cat(path)
        except FileNotFoundError as error:
            raise FileNotFoundError('Could not open %s' % path) from error
        return imageio.core.asarray(imageio.volread(img_bytes, 'TIFF'))
    return imread(path)


def terastitcher_order(dir_list):
    """Order a directory level created by terastitcher in increasing order for stacking.

    TIFF output from terastitcher creates nested y/x/z directories, with ranges of 6-digit numbers
    to indicate what datta is in a directory.
    """
    try:
        basenames = [os.path.basename(b) for b in dir_list]
        basenames = [os.path.splitext(b)[0] for b in basenames]

        def tera_str2int(val):
            index = val.find('-')
            if index >= 0:
                val = val[index:]
            return int(val)

        basenames = [b.split('_') for b in basenames]
        basenames = [[tera_str2int(p) for p in b] for b in basenames]

        basenames = sorted(enumerate(basenames), key=lambda x: x[1])

        result = [dir_list[b[0]] for b in basenames]
    except:
        logger.error('Could not correctly order dir_list: %s\n', '\n'.join(dir_list))
        raise
    return result


def execute(cmd):
    """Runs a command and simultaneously captures and provides the command's output."""
    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    for stdout_line in iter(popen.stdout.readline, ''):
        yield stdout_line.rstrip('\n')
    popen.stdout.close()
    return_code = popen.wait()
    logger.info('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)
