"""Library orchestrating StarMap terastitcher usage."""

import contextlib
import multiprocessing
import os
import re
import tempfile

import dask
import dask.array as da
import h5py
import numpy as np
from distributed.worker import logger

from . import cmd, io, io_lib, raw_data, storage, terastitcher_xml

# Regex to parse directory created by terastitcher.  It contains the y, x, z resolutions, in that order.
# Example: RES(4096x2048x32)
RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')


def stitch_round(raw_data_prefix,
                 rnd,
                 encoding,
                 processed_dir,
                 stitch_channel,
                 chunks,
                 threshold=0.6,
                 tiff_shape=(128, 512, 512),
                 num_threads=7,
                 debug=False,
                 force_remote=False,
                 worker_tmp=None,
                 tiff_tmp=None,
                 overwrite=False,
                 use_gpu=False):
    """Stitch fov tiles for all rounds of a dataset.

    Parameters
    ----------
    raw_data_prefix : str
        Prefix (including absolute directory) for a round of data from the microscope.
    rnd : int
        Round number to associate with this prefix
    encoding : list of str
        The encoding of each channel (e.g. names of nucleotides, dyes, stains)
    processed_dir: str
        Top-level directory to store processed data files.
    stitch_channel : int or 'all'
        Channel to use for stitching, or 'all' to merge all available channels.
    chunks : dct from string to int
        Chunking to use for each dimension while writing final zarr output
    threshold : float between 0 and 1
        Terastitcher threshold level on the quality of the overlap calculations.  Multiple calculations are done
        per boundary, and those with threshold lower than this level are not used.
    tiff_shape : tuple of size 3
        Shape of intermediate TIFF files created by terastitcher.
    num_threads: int
        Number of threads terastitcher should use to stitch IMS files to TIFF files during
        final step of stitching.  This is a mostly I/O-bound operation, so this number should
        be low when using spinning disks to avoid read-write head thrashing.
    debug : bool
        When true, do not delete data from remote workers.  Useful for remote development.
    force_remote : bool
        Force the remote pathway to run, even locally (i.e. gsutil data to/from worker tmpdir)
    worker_tmp : str
        If data is remote or force_remote is True, where to write raw data on worker.  Parameter is passed
        in calls to tempfile module, which interprets None as a /tmp.
    tiff_tmp : str
        If data is remote or force_remote is True, where to write tiff data on worker.  Parameter is passed
        in calls to tempfile module, which interprets None as a /tmp.
    overwrite : bool
        Whether to overwrite existing stitched data
    use_gpu: bool
        Whether to do alignment step using GPU

    Returns
    -------
    delayed : dask.Delayed
        A delayed task which will run the stitching when computed.
    """
    if io.is_local(raw_data_prefix) != io.is_local(processed_dir):
        raise ValueError('Raw data (%s) and processed data (%s) have to both be local or remote' %
                         (raw_data_prefix, processed_dir))

    if force_remote or not io.is_local(raw_data_prefix):
        stitcher = RemoteStitcher(raw_data_prefix, processed_dir, threshold, tiff_shape, num_threads, chunks, debug,
                                  worker_tmp, tiff_tmp, overwrite, use_gpu)
    else:
        stitcher = LocalStitcher(raw_data_prefix, processed_dir, threshold, tiff_shape, num_threads, chunks, debug,
                                 worker_tmp, tiff_tmp, overwrite, use_gpu)

    return stitcher.stitch(rnd, encoding, stitch_channel)


class Stitcher:
    """Runs terastitcher algorithm to stitch IMS files and output TIFF files."""
    def __init__(self, raw_data_prefix, processed_dir, threshold, tiff_shape, num_threads, chunks, debug, worker_tmp,
                 tiff_tmp, overwrite, use_gpu):
        self.raw_data_prefix = raw_data_prefix
        self.processed_dir = processed_dir
        self.threshold = threshold
        self.tiff_shape = tiff_shape
        self.num_threads = num_threads
        self.chunks = chunks
        self.debug = debug
        self.worker_tmp = worker_tmp
        self.tiff_tmp = tiff_tmp
        self.overwrite = overwrite
        self.use_gpu = use_gpu

    @dask.delayed
    def stitch(self, rnd, encoding, stitch_chn):
        raise NotImplementedError

    def stitch_common(self, data_prefix, dirname_solve, dirname_stitched_tiff, rnd, encoding, stitch_channel):
        """Common code for terastitcher solving an IMS dataset on local disk.

        Parameters
        ----------
        data_prefix : str
            Full path prefix to raw IMS data for one round.
        dirname_solve : str
            Output directroy to store XML files from terastitcher solution.
        dirname_stitched_tiff : str
            Output directroy to store the TIFF files.
        rnd : int
            Round number
        encoding : list of str
            The encoding of each channel (e.g. names of nucleotides, dyes, stains)
        stitch_channel : int or 'all'
            Channel to use for tile cross-correlation, or 'all' to merge all available channels.
        """
        # Remove metadata file written, possibly by earlier runs.  It may confuse Terastitcher if re-running with
        # different parameters.
        if io.exists(dirname_solve):
            io.rmtree(dirname_solve, ignore_errors=False)
        io.makedirs(dirname_solve)

        if io.exists(dirname_stitched_tiff):
            io.rmtree(dirname_stitched_tiff, ignore_errors=False)
        io.makedirs(dirname_stitched_tiff)

        dirname_data = io.dirname(data_prefix)
        round_name = io.basename(data_prefix)

        mdata_bin = io.join(dirname_data, 'mdata.bin')
        if io.exists(mdata_bin):
            io.remove(mdata_bin)

        fname_bat = data_prefix + '.bat'
        alignment_params = raw_data.stitch_params(fname_bat)

        # IMPORTANT: corrects XML file written by microscope, which has the FOV's flipped compared to what
        # terastitcher requires.
        fname_xml_orig = data_prefix + '.xml'
        xml_orig = io.fopen(fname_xml_orig, 'r').read()

        xml_flipped = terastitcher_xml.flip(xml_orig)
        if stitch_channel == 'max':
            # Each FOV is merged across channels, with new data present in dirname_solve
            num_channels = max_project_round(data_prefix, dirname_solve)
            xml_flipped = terastitcher_xml.update_dir(xml_flipped, dirname_solve)
            solve_channel = 0
        else:
            # Terastitcher will operate on original data files.
            xml_flipped = terastitcher_xml.update_dir(xml_flipped, dirname_data)
            solve_channel = stitch_channel
            num_channels = None

        fname_xml = write_xml(dirname_solve, round_name, xml_flipped)
        logger.info('Running terastitcher: %s', fname_xml)

        imin_channel = f'--imin_channel={solve_channel}'
        base_cmd = ['terastitcher', '--noprogressbar', '--mdata_bin=/dev/null']
        commands = [
            ('import', ['--imin_plugin=IMS_HDF5', imin_channel, '--volin_plugin=TiledXY|3Dseries', '--imout_depth=16']),
            ('displcompute',
             ['--imin_plugin=IMS_HDF5', imin_channel, '--volin_plugin=TiledXY|3Dseries'] + alignment_params),
            ('displproj', []),
            ('displthres', [f'--threshold={self.threshold}']),
            ('placetiles', []),
        ]

        prev_xml = fname_xml
        for stage, args in commands:
            stage_xml = fname_xml[:-4] + f'_{stage}.xml'

            cmd_list = base_cmd + [f'--{stage}', f'--projin={prev_xml}', f'--projout={stage_xml}'] + args
            env = None

            if stage == 'displcompute':
                if self.use_gpu:
                    # Use standard command with USECUDA_X_NCC set.
                    env = os.environ.copy()
                    env['USECUDA_X_NCC'] = '1'
                else:
                    # Run on CPU in parallel using mpirun and parastitcher instead of 'terastitcher --noprogressbar'
                    # Use all available CPUs
                    num_cpus = multiprocessing.cpu_count()
                    cmd_list = [
                        'mpirun', '-n',
                        str(num_cpus), '--allow-run-as-root', 'python', '/usr/local/bin/parastitcher3.2.2.py'
                    ] + cmd_list[2:]

            cmd.execute(cmd_list, env=env)
            prev_xml = stage_xml

        depth, height, width = self.tiff_shape

        if stitch_channel == 'max':
            xml_stitched_solve = io.fopen(prev_xml, 'r').read()
            xml_stitched_tiff = terastitcher_xml.update_dir(xml_stitched_solve, dirname_data)
            xml_stitched_tiff = terastitcher_xml.update_num_channels(xml_stitched_tiff, num_channels)
            fname_xml_convert = write_xml(dirname_stitched_tiff, round_name, xml_stitched_tiff)
        else:
            fname_xml_convert = prev_xml

        cmd.execute([
            'mpirun',
            '-n',
            str(self.num_threads + 1),  # Add 1 for the master thread which schedules other threads.
            '--allow-run-as-root',
            'python',
            '/usr/local/bin/paraconverter2_3_4.py',
            '--mdata_fname=/dev/null',
            '--sfmt=TIFF (unstitched, 3D)',
            '--dfmt=TIFF (tiled, 4D)',
            '--fixed_tiling',
            f'-s={fname_xml_convert}',
            f'-d={dirname_stitched_tiff}',
            f'--height={height}',
            f'--width={width}',
            f'--depth={depth}',
        ])

        # Delete the mdata.bin -- it really can confuse future runs of terastitcher.
        if io.exists(mdata_bin):
            io.remove(mdata_bin)

        # Output file format is RES<resolution>/CH_<c>/<y>/<y>_<x>/<y>_<x>_<z>.tiff
        tiffs = io.glob(io.join(dirname_stitched_tiff, '*', '*', '*', '*', '*.tif'))
        if not tiffs:
            raise RuntimeError('No output found from terastitcher in %s' % dirname_stitched_tiff)

        resolution, _, _, dtype, _ = raw_data.ims_metadata(data_prefix)

        arr = tiff_round(dirname_stitched_tiff, self.tiff_shape, dtype)
        arr = raw_data.create_xarray(arr, rnd, encoding, resolution)
        arr.attrs['processing'] = [{
            'name': 'stitch',
            'algorithm': 'terastitch',
            'stitch_channel': stitch_channel,
            'threshold': self.threshold
        }]
        arr = arr.chunk(self.chunks)
        task = storage.write_array(arr, self.processed_dir, self.overwrite)

        logger.info('Writing out stitched tiff stacks to zarr array')
        return dask.compute(task, scheduler='processes', num_workers=self.num_threads)


class LocalStitcher(Stitcher):
    """Implementation of Stitcher to run terastitcher on a machine with direct access to data."""
    @dask.delayed
    def stitch(self, rnd, encoding, stitch_chn):
        dirname_stitched_solve = io.join(self.processed_dir, 'stitched_solve')
        dirname_stitched_tiff = io.join(self.processed_dir, 'stitched_tiff')
        return self.stitch_common(self.raw_data_prefix, dirname_stitched_solve, dirname_stitched_tiff, rnd, encoding,
                                  stitch_chn)


class RemoteStitcher(Stitcher):
    """Implementation of Stitcher to run terastitcher on a remote machine which needs to copy data from Google Cloud."""
    @dask.delayed
    def stitch(self, rnd, encoding, stitch_chn):
        pattern_raw_ims = self.raw_data_prefix + '*'
        round_prefix = io.basename(self.raw_data_prefix)

        transfer_list = [f for f in io.glob(pattern_raw_ims) if 'Fusion' not in f]
        if not transfer_list:
            raise RuntimeError('Files missing: %s' % pattern_raw_ims)

        with dir_context(basedir=self.worker_tmp, cleanup=not self.debug) as workdir:
            with dir_context(basedir=self.tiff_tmp, cleanup=not self.debug) as tiffdir:
                # Copy data files locally.
                dirname_dataset = io.join(workdir, 'data')
                dirname_stitched_solve = io.join(workdir, 'stitched_solve')
                dirname_stitched_tiff = io.join(tiffdir, 'stitched_tiff')

                io.makedirs(dirname_dataset)
                cmd.execute(['gsutil', '-mq', 'cp'] + transfer_list + [dirname_dataset])

                data_prefix = io.join(dirname_dataset, round_prefix)
                result = self.stitch_common(data_prefix, dirname_stitched_solve, dirname_stitched_tiff, rnd, encoding,
                                            stitch_chn)

                # Copy XML solution files (including intermediate results)  to remote destination.
                dirname_stitched_solve_remote = io.join(self.processed_dir, 'stitched_solve')
                glob_xml_solve = io.join(dirname_stitched_solve, '*.xml')
                io.makedirs(dirname_stitched_solve_remote, exist_ok=True)
                cmd.execute(['gsutil', '-mq', 'cp', glob_xml_solve, dirname_stitched_solve_remote])

        return result


def max_project_round(round_prefix, output_dir):
    pattern = round_prefix + '_F*.ims'
    src_files = [f for f in io.glob(pattern) if 'Fusion' not in f]
    num_channels = None
    for src_file in src_files:
        dst_file = io.join(output_dir, io.basename(src_file))
        logger.info('  Max project %s to %s', src_file, dst_file)
        with h5py.File(src_file, 'r') as src, h5py.File(dst_file, 'w') as dst:
            num_channels = max_project(src, dst)
        del src
        del dst
    return num_channels


def max_project(src, dst):
    # Copy over dataset metadata
    src.copy('DataSetInfo', dst)
    src.copy('DataSetTimes', dst)

    timepoint = 'DataSet/ResolutionLevel 0/TimePoint 0'

    # Copy over image metadata
    dst.create_group(f'{timepoint}/Channel 0')
    for dim in ['X', 'Y', 'Z']:
        name = f'ImageSize{dim}'
        data = src[f'{timepoint}/Channel 0'].attrs[name]
        dst[f'{timepoint}/Channel 0'].attrs.create(name, data)

    chn = 0
    arr_list = []
    while True:  # Loop over channels until we get them all.
        try:
            arr_h5 = src[f'{timepoint}/Channel %d/Data' % chn]
        except KeyError:
            break
        arr = da.from_array(arr_h5, chunks=arr_h5.shape)
        arr_list.append(arr)
        chn += 1
    result = da.max(da.stack(arr_list), axis=0)
    dataset = dst.require_dataset(f'{timepoint}/Channel 0/Data', shape=result.shape, dtype=result.dtype)
    da.store(result, dataset, scheduler='threads')
    return chn


def tiff_round(dirname, tiff_shape, dtype):
    """Create xarray.DataArray backed by terastitcher tiff files.

    The walking of the directory tree was empirically deduced by examination of data.

    Parameters
    ----------
    dirname : str
        Directory containing hierarchy of tiff files output by terastitcher.
    tiff_shape : tuple of length 3
        The shape of tiff files.
    dtype : numpy dtype
        Type of data stored in tiff files.

    Returns
    -------
    data : xarray.DataArray with dims: 'channel', 'z', 'y', 'x'
    """
    res_dir, shape_zyx = parse_res_dir(dirname)
    res_dir = io.join(dirname, res_dir)

    channels = [c for c in sorted(io.listdir(res_dir)) if c != 'cmap.bin']
    expected = [f'CH_{c}' for c in range(len(channels))]
    if channels != expected:
        raise RuntimeError('Unexpected set of channel directories found in %s: %s' % (res_dir, channels))

    remainders = shape_zyx % tiff_shape

    ch_arrays = []
    for chn_name in channels:
        ch_dir = io.join(res_dir, chn_name)
        curr_shape = list(tiff_shape)
        y_dirs = [io.join(ch_dir, f) for f in io.listdir(ch_dir) if f != 'mdata.bin']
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
    logger.info('Writing XML file %s', fname)
    with io.fopen(fname, 'w') as fout:
        fout.write(data)
    return fname
