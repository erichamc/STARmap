"""Library orchestrating StarMap terastitcher usage."""

import contextlib
import os
import re
import subprocess
import tempfile

import dask
import dask.array as da
from distributed.worker import logger
import numpy as np

from . import io
from . import io_lib
from . import raw_data
from . import storage
from . import terastitcher_xml

# Regex to parse directory created by terastitcher.  It contains the y, x, z resolutions, in that order.
# Example: RES(4096x2048x32)
RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def process_dataset(data_dir,
                    dataset,
                    round_dct,
                    stitch_channels_dct,
                    tiff_shape,
                    num_threads_stitch,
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
      num_threads_stitch: Number of threads terastitcher should use to stitch IMS files to TIFF files during
                           final step of stitching.  This is a mostly I/O-bound operation, so this number should
                           be low when using spinning disks to avoid read-write head thrashing.
      debug: Debug mode does not delete data from remote workers.  Useful for remote development.
      force_remote: Force the remote pathway to run, even locally (i.e. gsutil data to/from worker tmpdir)
    """
    r_keys = set(round_dct.keys())
    sc_keys = set(stitch_channels_dct.keys())
    if r_keys != sc_keys:
        raise ValueError('round_dct keys (%s) and stitch_channels_dct keys (%s) are not the same' % r_keys, sc_keys)

    if force_remote or not io.is_local(data_dir):
        stitcher = RemoteStitcher(data_dir, dataset, tiff_shape, num_threads_stitch, debug)
    else:
        stitcher = LocalStitcher(data_dir, dataset, tiff_shape, num_threads_stitch, debug)

    tasks = {}
    for rnd, round_name in round_dct.items():
        stitch_channel = stitch_channels_dct[rnd]
        tasks[rnd] = stitcher.process_round(rnd, round_name, stitch_channel)
    return tasks


class Stitcher:
    def __init__(self, data_dir, dataset, tiff_shape, num_threads_stitch, debug=False):
        self.data_dir = data_dir
        self.dataset = dataset
        self.tiff_shape = tiff_shape
        self.num_threads_stitch = num_threads_stitch
        self.debug = debug

    def process_round(self, rnd, round_name, stitch_channel):
        chn_name = f'C{stitch_channel}' if isinstance(stitch_channel, int) else stitch_channel
        solve_result = self.solve(rnd, round_name, chn_name)
        tasks = {}
        _, _, num_channels, _, _ = raw_data.ims_metadata(self.data_dir, self.dataset, round_name)
        for chn in range(num_channels):
            tasks[chn] = self.stitch(rnd, round_name, chn, solve_result)
        return tasks

    @dask.delayed
    def solve(self, rnd, round_name, chn_name):
        raise NotImplementedError

    @dask.delayed
    def stitch(self, rnd, round_name, chn, solve_result):
        raise NotImplementedError


class LocalStitcher(Stitcher):
    @dask.delayed
    def solve(self, rnd, round_name, chn_name):
        dirname_dataset = storage.dataset_path(self.data_dir, self.dataset, 'raw_tiff')
        dirname_stitched_solve = storage.dataset_path(self.data_dir, self.dataset, 'stitched_solve', rnd=rnd)
        solve_common(dirname_dataset, dirname_stitched_solve, round_name, chn_name)
        return dirname_stitched_solve

    @dask.delayed
    def stitch(self, rnd, round_name, chn, solve_result):
        dirname_raw_tiff = storage.dataset_path(self.data_dir, self.dataset, 'raw_tiff')
        dirname_stitched_solve = storage.dataset_path(self.data_dir, self.dataset, 'stitched_solve', rnd=rnd)
        dirname_stitched_tiff = storage.dataset_path(self.data_dir, self.dataset, 'stitched_tiff', rnd=rnd, chn=chn)
        stitch_common(dirname_raw_tiff, dirname_stitched_solve, round_name, chn, dirname_stitched_tiff, self.tiff_shape,
                      self.num_threads_stitch)
        return dirname_stitched_tiff


class RemoteStitcher(Stitcher):
    @dask.delayed
    def solve(self, rnd, round_name, chn_name):
        dirname_raw_tiff = storage.dataset_path(self.data_dir, self.dataset, 'raw_tiff')
        prefix_raw_tiff = io.join(dirname_raw_tiff, round_name)
        pattern_raw_tiff = prefix_raw_tiff + f'*{chn_name}.tif'

        fname_xml = io.join(dirname_raw_tiff, round_name + '.xml')
        fname_bat = io.join(dirname_raw_tiff, round_name + '.bat')

        transfer_list = list(io.glob(pattern_raw_tiff)) + [fname_xml, fname_bat]
        with dir_context(basedir='/workdir', cleanup=not self.debug) as workdir:
            # Copy raw tiff files locally.
            dirname_raw = io.join(workdir, 'raw_tiff')
            io.makedirs(dirname_raw)
            execute(['gsutil', '-mq', 'cp'] + transfer_list + [dirname_raw])

            dirname_stitched_solve = io.join(workdir, 'stitched_solve')
            solve_common(dirname_raw, dirname_stitched_solve, round_name, chn_name)

            # Copy XML solution files (including intermediate results)  to remote destination.
            dirname_stitched_solve_remote = storage.dataset_path(self.data_dir, self.dataset, 'stitched_solve', rnd=rnd)
            io.makedirs(dirname_stitched_solve_remote, exist_ok=True)
            glob_xml_solve = io.join(dirname_stitched_solve, '*.xml')
            execute(['gsutil', '-mq', 'cp', glob_xml_solve, dirname_stitched_solve_remote])
        return dirname_stitched_solve_remote

    @dask.delayed
    def stitch(self, rnd, round_name, chn, solve_result):
        dirname_raw_tiff_remote = storage.dataset_path(self.data_dir, self.dataset, 'raw_tiff')
        prefix_raw_tiff = io.join(dirname_raw_tiff_remote, round_name)
        pattern_raw_tiff = prefix_raw_tiff + f'*C{chn}.tif'
        transfer_raw_tiff_list = list(io.glob(pattern_raw_tiff))

        dirname_stitched_solve_remote = storage.dataset_path(self.data_dir, self.dataset, 'stitched_solve', rnd=rnd)

        with dir_context(basedir='/workdir', cleanup=not self.debug) as workdir:
            dirname_raw_tiff = io.join(workdir, 'raw_tiff')
            dirname_stitched_solve = io.join(workdir, 'stitched_solve')
            dirname_stitched_tiff = io.join(workdir, 'stitched_tiff')

            # Copy XML solution files locally.
            io.makedirs(dirname_stitched_solve)
            execute(['gsutil', '-mq', 'cp', dirname_stitched_solve_remote + '/*', dirname_stitched_solve])

            # Copy raw tiff files locally.
            io.makedirs(dirname_raw_tiff)
            execute(['gsutil', '-mq', 'cp'] + transfer_raw_tiff_list + [dirname_raw_tiff])

            stitch_common(dirname_raw_tiff, dirname_stitched_solve, round_name, chn, dirname_stitched_tiff,
                          self.tiff_shape, self.num_threads_stitch)

            # Copy stitched tiff directory heiarchy to remote destination.
            dirname_stitched_tiff_remote = storage.dataset_path(self.data_dir,
                                                                self.dataset,
                                                                'stitched_tiff',
                                                                rnd=rnd,
                                                                chn=chn)
            io.makedirs(dirname_stitched_tiff_remote, exist_ok=True)
            execute(['gsutil', '-mq', 'cp', '-r', dirname_stitched_tiff + '/*', dirname_stitched_tiff_remote])
        return dirname_stitched_tiff_remote


def solve_common(dirname_dataset, dirname_solve, round_name, chn_name):
    """Common code for terastitcher solving an IMS dataset on local disk.

    Args:
      dirname_dataset: Input directory containing raw IMS data.
      dirname_solve: Output directroy to store XML files from terastitcher solution.
      round_name: Prefix of IMS files for given round of data.
      stitch_channel: Channel to use for tile cross-correlation.  integer, or 'all' to merge all available channels.
    """
    # Remove metadata file written, possibly by earlier runs.  It may confuse Terastitcher if re-running with
    # different parameters.
    mdata_bin = io.join(dirname_dataset, 'mdata.bin')
    if io.exists(mdata_bin):
        io.remove(mdata_bin)

    if io.exists(dirname_solve):
        io.rmtree(dirname_solve, ignore_errors=False)
    io.makedirs(dirname_solve)

    # Update the solver XML to use the extracted TIFF files.
    # IMPORTANT: corrects XML file written by microscope, which has the FOV's flipped compared to what
    # terastitcher requires.
    fname_xml_orig = io.join(dirname_dataset, round_name + '.xml')
    xml_orig = io.fopen(fname_xml_orig, 'r').read()

    xml_flipped = terastitcher_xml.flip(xml_orig)
    xml_flipped = terastitcher_xml.update_dir(xml_flipped, dirname_dataset)
    xml_flipped = terastitcher_xml.update_tiff_and_channel_name(xml_flipped, chn_name)
    xml_flipped = terastitcher_xml.update_num_channels(xml_flipped, 1)
    fname_xml = write_xml(dirname_solve, round_name, xml_flipped)

    fname_bat = io.join(dirname_dataset, round_name + '.bat')
    alignment_params = raw_data.stitch_params(fname_bat)

    solve_commands(fname_xml, alignment_params)

    # Delete the mdata.bin -- it really can confuse future runs of terastitcher.
    if io.exists(mdata_bin):
        io.remove(mdata_bin)


def solve_commands(fname_xml, alignment_params, threshold=0.6):
    logger.info('Running terastitcher: %s', fname_xml)

    base_cmd = ['terastitcher', '--noprogressbar', '--mdata_bin=/dev/null']
    commands = [
        ('import', ['--imin_plugin=tiff3D', '--volin_plugin=TiledXY|3Dseries', '--imout_depth=16']),
        ('displcompute', ['--imin_plugin=tiff3D', '--volin_plugin=TiledXY|3Dseries'] + alignment_params),
        ('displproj', []),
        ('displthres', [f'--threshold={threshold}']),
        ('placetiles', []),
    ]

    env = os.environ.copy()
    env['USECUDA_X_NCC'] = '1'

    prev_xml = fname_xml
    for stage, args in commands:
        stage_xml = fname_xml[:-4] + f'_{stage}.xml'
        cmd = base_cmd + [f'--{stage}', f'--projin={prev_xml}', f'--projout={stage_xml}'] + args
        execute(cmd, env=env)
        prev_xml = stage_xml


def stitch_common(dirname_raw_tiff, dirname_solve, round_name, chn, dirname_stitched_tiff, tiff_shape, num_threads):
    # Remove metadata file written, possibly by earlier runs.  It may confuse Terastitcher if re-running with
    # different parameters.
    mdata_bin = io.join(dirname_raw_tiff, 'mdata.bin')
    if io.exists(mdata_bin):
        io.remove(mdata_bin)

    if io.exists(dirname_stitched_tiff):
        io.rmtree(dirname_stitched_tiff, ignore_errors=False)
    io.makedirs(dirname_stitched_tiff)

    fname_solve = io.join(dirname_solve, round_name + '_placetiles.xml')
    xml_solve = io.fopen(fname_solve, 'r').read()

    xml_tiff = terastitcher_xml.update_dir(xml_solve, dirname_raw_tiff)
    xml_tiff = terastitcher_xml.update_channel(xml_tiff, chn)
    fname_xml = write_xml(dirname_stitched_tiff, round_name + '_placetiles', xml_tiff)

    depth, height, width = tiff_shape

    io.makedirs(dirname_stitched_tiff, exist_ok=True)
    cmd = [
        'mpirun',
        '-n',
        str(num_threads + 1),
        '--allow-run-as-root',
        'python',
        '/usr/local/bin/paraconverter2_3_4.py',
        '--mdata_fname=/dev/null',
        '--sfmt=TIFF (unstitched, 3D)',
        '--dfmt=TIFF (tiled, 3D)',
        '--fixed_tiling',
        f'-s={fname_xml}',
        f'-d={dirname_stitched_tiff}',
        f'--height={height}',
        f'--width={width}',
        f'--depth={depth}',
    ]
    execute(cmd)

    # Output file format is RES<resolution>/<y>/<y>_<x>/<y>_<x>_<z>.tiff
    tiffs = io.glob(io.join(dirname_stitched_tiff, '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher in %s' % dirname_stitched_tiff)

    # Delete the mdata.bin -- it really can confuse future runs of terastitcher.
    if io.exists(mdata_bin):
        io.remove(mdata_bin)


def tiff_dataset(data_dir, dataset, tiff_shape, dtype, rnds=None):
    if rnds is None:
        rnds = storage.get_rounds(data_dir, dataset, 'stitched_tiff')
    return {rnd: tiff_round(data_dir, dataset, rnd, tiff_shape, dtype) for rnd in rnds}


# TODO: Get shape and dtype directly from files, rather than passing in expected values.
def tiff_round(data_dir, dataset, rnd, tiff_shape, dtype):
    """Create dask.Array backed by terastitcher tiff files.

    The walking of the directory tree was empirically deduced by examination of data.

    Args:
      dirname_tiff: Directory containing hierarchy of tiff files output by terastitcher.
      tiff_shape: (z,y,x) Shape of tiff files.
      dtype: Type of data stored in tiff files.
    """
    dirname_tiff = storage.dataset_path(data_dir, dataset, 'stitched_tiff', rnd)
    channels = sorted(io.listdir(dirname_tiff))
    expected = [f'C{c}' for c in range(len(channels))]
    if channels != expected:
        raise RuntimeError('Non-contiguous set of channels found in %s: %s' % (dirname_tiff, channels))

    shape_zyx = None
    remainders = None

    ch_arrays = []
    for chn in range(len(channels)):
        ch_dir = storage.dataset_path(data_dir, dataset, 'stitched_tiff', rnd, chn)
        res_dir, shape_found = parse_res_dir(ch_dir)
        if shape_zyx is None:
            shape_zyx = shape_found
            remainders = shape_zyx % tiff_shape
        elif not (shape_found == shape_zyx).all():
            raise ValueError('Mismatch in stitched shape for channel %s: %s != %s' % (chn, shape_found, shape_zyx))

        curr_shape = list(tiff_shape)
        tiff_dir = io.join(ch_dir, res_dir)
        y_dirs = [io.join(tiff_dir, f) for f in io.listdir(tiff_dir) if f != 'mdata.bin']
        y_dirs = list(reversed(terastitcher_order(y_dirs)))  # Not sure why we need to reverse
        y_arrays = []
        for y_index, y_dir in enumerate(y_dirs):
            is_y_last = y_index == len(y_dirs) - 1
            curr_shape[1] = remainders[1] if (is_y_last and remainders[1]) else tiff_shape[1]
            x_dirs = [io.join(y_dir, f) for f in io.listdir(y_dir)]
            x_dirs = terastitcher_order(x_dirs)
            x_arrays = []
            for x_index, x_dir in enumerate(x_dirs):
                is_x_last = (x_index == len(x_dirs) - 1)
                curr_shape[2] = remainders[2] if (is_x_last and remainders[2]) else tiff_shape[2]
                z_files = [io.join(x_dir, f) for f in io.listdir(x_dir)]
                z_files = terastitcher_order(z_files)
                z_arrays = []
                for z_index, filename in enumerate(z_files):
                    is_z_last = (z_index == len(z_files) - 1)
                    curr_shape[0] = remainders[0] if (is_z_last and remainders[0]) else tiff_shape[0]
                    logger.debug('Expecting shape=%s from filename=%s', curr_shape, filename)
                    delayed_image = dask.delayed(io_lib.read_tiff)(filename)
                    z_arrays.append(da.from_delayed(delayed_image, dtype=dtype, shape=curr_shape))
                x_arrays.append(da.concatenate(z_arrays, axis=0))
            y_arrays.append(da.concatenate(x_arrays, axis=2))
        ch_arrays.append(da.concatenate(y_arrays, axis=1))
    return da.stack(ch_arrays)


def parse_res_dir(dirname):
    res_dirs = [f for f in io.listdir(dirname) if f.startswith('RES(')]
    if len(res_dirs) != 1:
        raise ValueError('Expect exactly 1 resolution directory in %s, got: %s' % (dirname, res_dirs))
    res_dir = res_dirs[0]
    match = RES_RE.search(res_dir)
    if not match:
        raise ValueError('Could not parse resolution directory: %s' % res_dir)
    return res_dir, np.array(match.group('z', 'y', 'x'), dtype=np.int)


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


def dir_context(basedir, cleanup=True):
    """Creates a temporary directory.  Used for remote workers, which keep temp copies of data during work."""
    io.makedirs(basedir, exist_ok=True)
    if cleanup:
        return tempfile.TemporaryDirectory(dir=basedir)  # Yields a directory that will be deleted on leaving context.
    dtemp = tempfile.mkdtemp(dir=basedir)  # Creates directory.
    return contextlib.nullcontext(dtemp)  # Yields the passed-in argument - no cleanup.


def write_xml(dirname, basename, data):
    """Helper method to write xml for the given round in a specific directory."""
    io.makedirs(dirname, exist_ok=True)
    fname = io.join(dirname, basename + '.xml')
    with io.fopen(fname, 'w') as fout:
        fout.write(data)
    return fname


def execute(cmd, env=None):
    """Runs a command and simultaneously captures and provides the command's output."""
    logger.info('Executing command %s', cmd)

    # Not sure if the following is safe in the presence of threads.

    # import signal
    # import ctypes
    # libc = ctypes.CDLL('libc.so.6')

    # def set_pdeathsig(sig=signal.SIGKILL):
    #     def deathsig_callable():
    #         return libc.prctl(1, sig)

    #     return deathsig_callable

    # popen = subprocess.Popen(cmd,
    #                          stdout=subprocess.PIPE,
    #                          stderr=subprocess.STDOUT,
    #                          universal_newlines=True,
    #                          preexec_fn=set_pdeathsig(signal.SIGTERM))

    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env)
    for stdout_line in iter(popen.stdout.readline, ''):
        logger.info(stdout_line.rstrip('\n'))
    popen.stdout.close()
    return_code = popen.wait()
    logger.info('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)
