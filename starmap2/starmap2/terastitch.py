"""Stitching library."""

import contextlib
import logging
import os
import re
import subprocess
import tempfile

import dask
import dask.array as da
import h5py
import numpy as np
from skimage.io import imread

from . import flip_xml
from . import io
from . import raw_data
from . import storage

# Regex to parse directory created my terastitcher.  It contains the y, x, z resolutions, in that order.
# Example: RES(4096x2048x32)
RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def stitch(data_dir, dataset, round_dct, local=False, merge_channel='all', num_threads_convert=2):
    stitch_fn = stitch_round_local if local else stitch_round_remote
    tasks = []
    for rnd, round_name in round_dct.items():
        task = dask.delayed(stitch_fn)(data_dir, dataset, rnd, round_name, merge_channel, num_threads_convert)
        tasks.append(task)
    return tasks


def stitch_round_remote(data_dir, dataset, rnd, round_name, merge_channel, num_threads_convert):
    round_prefix = raw_data.round_prefix(data_dir, dataset, round_name)
    transfers = [f for f in io.sm_glob(round_prefix + '*') if 'Fusion' not in f]

    with dir_context(basedir='/worker', cleanup=True) as workdir:
        dirname_raw = io.sm_join(workdir, 'raw')

        io.sm_makedirs(dirname_raw)
        cmd = ['gsutil', '-m', 'cp'] + list(transfers) + [dirname_raw]
        for output_line in execute(cmd):
            print(output_line, end='')

        dirname_stitched_solve = io.sm_join(workdir, 'stitched_solve')
        dirname_stitched_tiff = io.sm_join(workdir, 'stitched_tiff')
        arr = stitch_round(dirname_raw, dirname_stitched_solve, dirname_stitched_tiff, round_name, merge_channel,
                           num_threads_convert)
        tasks = storage.write_round_zarr(arr, data_dir, dataset, 'stitched_%s' % merge_channel, rnd)
        return dask.compute(tasks)


def dir_context(basedir, cleanup=True):
    if cleanup:
        return tempfile.TemporaryDirectory(dir=basedir)  # Yields a directory that will be deleted on leaving context.
    dtemp = tempfile.mkdtemp(dir=basedir)  # Creates directory.
    return contextlib.nullcontext(dtemp)  # Simply yields passed-in argument - no cleanup.


def stitch_round_local(data_dir, dataset, rnd, round_name, merge_channel, num_threads_convert):
    dirname_dataset = raw_data.dataset_prefix(data_dir, dataset)
    dirname_stitched_solve = storage.dataset_path(data_dir, dataset, 'stitched_%s_solve' % merge_channel, rnd=rnd)
    dirname_stitched_tiff = storage.dataset_path(data_dir, dataset, 'stitched_%s_tiff' % merge_channel, rnd=rnd)

    arr = stitch_round(dirname_dataset, dirname_stitched_solve, dirname_stitched_tiff, round_name, merge_channel,
                       num_threads_convert)
    tasks = storage.write_round_zarr(arr, data_dir, dataset, 'stitched_%s' % merge_channel, rnd)
    return dask.compute(tasks)


def stitch_round(dirname_dataset_local, dirname_stitched_solve_local, dirname_stitched_tiff_local, round_name,
                 merge_channel, num_threads_convert):
    round_prefix = io.sm_join(dirname_dataset_local, round_name)
    xml_raw = io.sm_open(round_prefix + '.xml', 'r').read()
    xml_flipped = flip_xml.flip(xml_raw)

    if merge_channel == 'all':
        xml_flipped = flip_xml.update_dir(xml_flipped, dirname_stitched_solve_local)
        # For each FOV, merge all channels into a new single-file channel.
        merge_channels_round(round_prefix, dirname_stitched_solve_local)
        solve_channel = 0
    else:
        xml_flipped = flip_xml.update_dir(xml_flipped, dirname_dataset_local)
        solve_channel = merge_channel

    def write_xml(dirname, data):
        io.sm_makedirs(dirname, exist_ok=True)
        fname = io.sm_join(dirname, round_name + '.xml')
        with io.sm_open(fname, 'w') as fout:
            fout.write(data)
        return fname

    fname_xml = write_xml(dirname_stitched_solve_local, xml_flipped)

    stitch_metadata = raw_data.stitch_metadata(round_prefix)
    fname_xml_stitched_solve = solve(fname_xml, stitch_metadata, solve_channel)

    _, fov_shape, num_channels, dtype = raw_data.ims_metadata(round_prefix)
    if merge_channel == 'all':
        xml_stitched_solve = io.sm_open(fname_xml_stitched_solve, 'r').read()
        xml_stitched_tiff = flip_xml.update_dir(xml_stitched_solve, dirname_dataset_local)
        xml_stitched_tiff = flip_xml.update_channels(xml_stitched_tiff, num_channels)
        fname_xml_convert = write_xml(dirname_stitched_tiff_local, xml_stitched_tiff)
    else:
        fname_xml_convert = fname_xml_stitched_solve

    convert(fname_xml_convert, dirname_stitched_tiff_local, num_threads_convert)
    return terastitch_data(dirname_stitched_tiff_local, fov_shape, dtype)


def merge_channels_round(round_prefix, output_dir):
    io.sm_makedirs(output_dir, exist_ok=False)
    pattern = round_prefix + '_F*.ims'
    src_files = [f for f in io.sm_glob(pattern) if 'Fusion' not in f]
    for src_file in src_files:
        dst_file = io.sm_join(output_dir, io.sm_basename(src_file))
        logging.info('Merging %s', src_file)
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


def solve(fname_xml, alignment_params, merge_channel):
    logging.info('Running terastitcher:\nxml: %s\nalignment_params: %s\nmerge_channel: %s', fname_xml, alignment_params,
                 merge_channel)
    dir_path = os.path.dirname(os.path.realpath(__file__))
    stitch_bin = io.sm_join(dir_path, 'stitch_solve.sh')
    cmd = [stitch_bin, fname_xml, alignment_params, str(merge_channel)]
    output_line = None
    for output_line in execute(cmd):
        print(output_line, end='')
    fname_solution = output_line.strip()
    return fname_solution


def convert(fname_xml, stitched_tiff_dir, num_threads=1):
    dir_path = os.path.dirname(os.path.realpath(__file__))
    stitch_bin = io.sm_join(dir_path, 'stitch_convert.sh')
    # The converter runs in parallel and uses one thread as the master thread.
    # Need to add 1 to num_threads so that the converter spawn num_threads worker
    # threads, in addition to the master thread.
    cmd = [stitch_bin, fname_xml, stitched_tiff_dir, str(num_threads + 1)]

    for output_line in execute(cmd):
        print(output_line, end='')

    tiffs = io.sm_glob(io.sm_join(stitched_tiff_dir, '*', '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher')


def terastitch_data(stitched_dir, fixed_shape, dtype):
    res_dirs = [f for f in io.sm_listdir(stitched_dir) if f.startswith('RES(')]
    if len(res_dirs) != 1:
        raise ValueError('Expect exactly 1 resolution directory, got: %s' % res_dirs)
    res_dir = res_dirs[0]
    match = RES_RE.search(res_dir)
    if not match:
        raise ValueError('Could not parse resolution directory: %s' % res_dir)
    full_shape_zyx = np.array(match.group('z', 'y', 'x'), dtype=np.int)

    num_channels = len(io.sm_glob(io.sm_join(stitched_dir, res_dir, 'CH_*')))
    logging.info('Reading Terastitcher tiff files with full_shape_zyx=%s and num_colors=%s', full_shape_zyx,
                 num_channels)

    remainders = full_shape_zyx % fixed_shape

    ch_arrays = []
    curr_shape = list(fixed_shape)

    for channel in range(num_channels):
        ch_dir = io.sm_join(stitched_dir, res_dir, f'CH_{channel}')
        y_dirs = [io.sm_join(ch_dir, f) for f in io.sm_listdir(ch_dir) if f != 'mdata.bin']
        y_dirs = list(reversed(terastitcher_order(y_dirs)))  # Not sure why we need to reverse
        y_arrays = []
        for y_index, y_dir in enumerate(y_dirs):
            is_y_last = y_index == len(y_dirs) - 1
            curr_shape[1] = remainders[1] if (is_y_last and remainders[1]) else fixed_shape[1]
            x_dirs = [io.sm_join(y_dir, f) for f in io.sm_listdir(y_dir)]
            x_dirs = terastitcher_order(x_dirs)
            x_arrays = []
            for x_index, x_dir in enumerate(x_dirs):
                is_x_last = (x_index == len(x_dirs) - 1)
                curr_shape[2] = remainders[2] if (is_x_last and remainders[2]) else fixed_shape[2]
                z_files = [io.sm_join(x_dir, f) for f in io.sm_listdir(x_dir)]
                z_files = terastitcher_order(z_files)
                z_arrays = []
                for z_index, filename in enumerate(z_files):
                    is_z_last = (z_index == len(z_files) - 1)
                    curr_shape[0] = remainders[0] if (is_z_last and remainders[0]) else fixed_shape[0]
                    filename = io.sm_join(x_dir, filename)
                    logging.info('Reading shape=%s from filename=%s', curr_shape, filename)
                    delayed_image = dask.delayed(imread)(filename)
                    z_arrays.append(da.from_delayed(delayed_image, dtype=dtype, shape=curr_shape))
                x_arrays.append(da.concatenate(z_arrays, axis=0))
            y_arrays.append(da.concatenate(x_arrays, axis=2))
        ch_arrays.append(da.concatenate(y_arrays, axis=1))
    return da.stack(ch_arrays)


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

        basenames = [(i, b) for i, b in enumerate(basenames)]
        basenames = sorted(basenames, key=lambda x: x[1])

        result = [dir_list[b[0]] for b in basenames]
    except:
        logging.error('Could not correctly order dir_list: %s\n', '\n'.join(dir_list))
        raise
    return result


def execute(cmd):
    """Runs a command and simultaneously captures and provides the command's output."""
    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    for stdout_line in iter(popen.stdout.readline, ""):
        yield stdout_line
    popen.stdout.close()
    return_code = popen.wait()
    logging.info('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)
