"""Library orchestrating StarMap terastitcher usage."""

import contextlib
import logging
import multiprocessing
import os
import re
import tempfile

import dask
import dask.array as da
import numpy as np

from starmap import storage
from starmap.storage import terastitcher_xml
from starmap.utils import command_lib, io_lib, os_lib

logger = logging.getLogger(__name__)

# Regex to parse directory created by terastitcher.  It contains the y, x, z resolutions, in that order.
# Example: RES(4096x2048x32)
RES_RE = re.compile(r"RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$")


class TerastitchError(Exception):
    """An error occurred during stitching with terastitcher."""


def terastitch_round(
    tiff_directory,
    dtype,
    processed_path,
    chunks,
    solutions_path,
    stitch_channel,
    stitch_params,
    threshold=0.6,
    num_threads=7,
    debug=False,
    worker_tmp="/workdir",
    overwrite=False,
    use_gpu=False,
    force_remote=False,
    solve_only=False,
    **kwargs,
):
    """Stitch fov tiles for all rounds of a dataset.

    Parameters
    ----------
    tiff_directory : str
        Directory containing TIFF stacks (by channel) for a round of data from the microscope.
    dtype : np.array dtype
        Expected dtype of data
    processed_path: str
        Directory to store processed image.
    chunks : tuple of size 3
        Output chunking.  Also the shape of intermediate TIFF files created by terastitcher.
    solutions_path: str
        Directory to store XML files from the terastitcher stages.
    stitch_channel : int
        Channel to use for stitching
    stitch_params: tuple of (z, y, x)
        Extra parameters for `displcompute` step of terastitcher command-line, e.g.: --sH=x --sV=y --sD=z
    threshold : float between 0 and 1
        Terastitcher threshold level on the quality of the overlap calculations.  Multiple calculations are done
        per boundary, and those with threshold lower than this level are not used.
    num_threads: int
        Number of threads terastitcher should use to stitch IMS files to TIFF files during
        final step of stitching.  This is a mostly I/O-bound operation, so this number should
        be low when using spinning disks to avoid read-write head thrashing.
    debug : bool
        When true, do not delete data from remote workers.  Useful for remote development.
    worker_tmp: str
        Local location on worker in which to store temporary files. Default is prod location.  Overridden for testing.
    overwrite : bool
        Whether to overwrite existing stitched data
    use_gpu: bool
        Whether to do alignment step using GPU
    force_remote : bool
        Force the remote pathway to run, even locally (i.e. gsutil data to/from worker tmpdir)

    Returns
    -------
    delayed : dask.Delayed
        A delayed task which will run the stitching when computed.
    """
    if os_lib.is_local(tiff_directory) != os_lib.is_local(processed_path):
        raise ValueError(
            "Raw data (%s) and processed data (%s) have to both be local or remote"
            % (tiff_directory, processed_path)
        )

    if force_remote or not os_lib.is_local(tiff_directory):
        clz = RemoteStitcher
    else:
        clz = LocalStitcher

    stitcher = clz(
        tiff_directory,
        dtype,
        processed_path,
        solutions_path,
        chunks,
        stitch_channel,
        stitch_params,
        threshold,
        num_threads,
        debug,
        worker_tmp,
        overwrite,
        use_gpu,
        solve_only
    )

    return stitcher.stitch()


class Stitcher:
    """Runs terastitcher algorithm to stitch IMS files and output TIFF files."""

    def __init__(
        self,
        tiff_directory,
        dtype,
        processed_path,
        solutions_path,
        chunks,
        stitch_channel,
        stitch_params,
        threshold,
        num_threads,
        debug,
        worker_tmp,
        overwrite,
        use_gpu,
        solve_only=False
    ):
        self.tiff_directory = tiff_directory
        self.dtype = dtype
        self.processed_path = processed_path
        self.solutions_path = solutions_path
        self.chunks = chunks
        self.stitch_channel = stitch_channel
        self.stitch_params = stitch_params
        self.threshold = threshold
        self.num_threads = num_threads
        self.debug = debug
        self.worker_tmp = worker_tmp
        self.overwrite = overwrite
        self.use_gpu = use_gpu
        self.solve_only = solve_only

    @dask.delayed
    def stitch(self):
        raise NotImplementedError

    def stitch_common(self, data_directory, dirname_solve, dirname_stitched_tiff):
        """Common code for terastitcher solving an IMS dataset on local disk.

        Parameters
        ----------
        data_directory : str
            Full path directory to raw TIFF data for one round.
        dirname_solve : str
            Output directroy to store XML files from terastitcher solution.
        dirname_stitched_tiff : str
            Output directroy to store the TIFF files.
        """
        # Extract IMS files into TIFF stacks in `dirname_solve`
        if os_lib.exists(dirname_solve):
            os_lib.rmtree(dirname_solve, ignore_errors=False)
        os_lib.makedirs(dirname_solve)

        # Each channel is imported, and the `stitch_channel` is used to calculate the stitching
        # solution.  Each channel's final xml file is stored in lexographic order within
        # `dirname_stitched_tiff`.
        if os_lib.exists(dirname_stitched_tiff):
            os_lib.rmtree(dirname_stitched_tiff, ignore_errors=False)
        os_lib.makedirs(dirname_stitched_tiff)

        for channel_dir in os_lib.listdir(data_directory):
            if not channel_dir.startswith("CH_"):
                raise ValueError("Bad channel directory: %s" % channel_dir)
            channel = int(channel_dir[3:])

            xml_fname_orig = os_lib.join(
                data_directory, channel_dir, channel_dir + ".xml"
            )
            dirname_solve_channel = os_lib.join(dirname_solve, channel_dir)
            os_lib.makedirs(dirname_solve_channel)
            xml_fname_solve = os_lib.join(dirname_solve_channel, channel_dir + ".xml")

            xml_data = os_lib.fopen(xml_fname_orig, "r").read()
            xml_data = terastitcher_xml.update_dir(
                xml_data, os_lib.join(data_directory, f"CH_{channel}")
            )
            os_lib.fopen(xml_fname_solve, "w").write(xml_data)

            compute = (
                channel == self.stitch_channel
            )  # Only do full computation on one channel.

            fname_channel_xml = self.initial_processing(xml_fname_solve, compute)
            os_lib.copy(fname_channel_xml, dirname_stitched_tiff)

        # A "placetiles.xml" should now exist in dirname_stitched_tiff
        # Each of the channels besides stitch_channel need to have their
        # fname_channel_xml updated so that their "STACKS" field matches that
        # of the placetiles.xml one (transferring solutions over).
        xml_placetiles_data = os_lib.fopen(list(os_lib.glob(os_lib.join(dirname_stitched_tiff, "*placetiles.xml")))[0], "r").read()
        for channel_dir in os_lib.listdir(data_directory):
            channel_xml_fn = list(os_lib.glob(os_lib.join(dirname_stitched_tiff, f"{channel_dir}*.xml")))[0]
            channel_xml_data = os_lib.fopen(channel_xml_fn, "r").read()
            channel_solution_xml_data = terastitcher_xml.copy_solution(channel_xml_data, xml_placetiles_data)
            os_lib.fopen(channel_xml_fn, "w").write(channel_solution_xml_data)

        # Ingest each channel's XML files and do final conversion to a stitched TIFF stack.
        self.full_stitch(dirname_stitched_tiff)

        # Output file format is RES<resolution>/CH_<c>/<y>/<y>_<x>/<y>_<x>_<z>.tiff
        tiffs = os_lib.glob(
            os_lib.join(dirname_stitched_tiff, "RES*", "CH_*", "*", "*_*", "*_*_*.tif")
        )
        if not tiffs:
            raise TerastitchError(
                "No output found from terastitcher in %s" % dirname_stitched_tiff
            )

        # Copy XML solution files (including intermediate results) to remote destination.
        os_lib.makedirs(self.solutions_path, exist_ok=True)
        solutions_glob = os_lib.join(dirname_solve, "*", "*.xml")
        final_glob = os_lib.join(dirname_stitched_tiff, "*.xml")
        txt_glob = os_lib.join(dirname_stitched_tiff, "*.txt")
        xml_files = (
            os_lib.glob(solutions_glob)
            + os_lib.glob(final_glob)
            + os_lib.glob(txt_glob)
        )
        for xml_file in xml_files:
            os_lib.copy(
                xml_file, os_lib.join(self.solutions_path, os_lib.basename(xml_file))
            )

        # Store terastitcher's output TIFF stacks dask zarr storage.
        arr = tiff_round(dirname_stitched_tiff, self.chunks, self.dtype)
        task = storage.write_array(arr, self.processed_path, overwrite=self.overwrite)

        logger.debug("Writing out stitched tiff stacks to zarr array")
        return dask.compute(task, scheduler="processes", num_workers=self.num_threads)

    def stitch_solve(self, data_directory, dirname_solve, dirname_stitched_tiff):
        """Code for terastitcher solving a tiff dataset.

        Parameters
        ----------
        data_directory : str
            Full path directory to raw TIFF data for one round.
        dirname_solve : str
            Output directroy to store XML files from terastitcher solution.
        dirname_stitched_tiff : str
            Output directroy to store the TIFF files.
        """
        if os_lib.exists(dirname_solve):
            os_lib.rmtree(dirname_solve, ignore_errors=False)
        os_lib.makedirs(dirname_solve)

        # The `stitch_channel` is used to calculate the stitching solution.
        if os_lib.exists(dirname_stitched_tiff):
            os_lib.rmtree(dirname_stitched_tiff, ignore_errors=False)
        os_lib.makedirs(dirname_stitched_tiff)

        for channel_dir in os_lib.listdir(data_directory):
            if not channel_dir.startswith("CH_"):
                raise ValueError("Bad channel directory: %s" % channel_dir)
            channel = int(channel_dir[3:])

            fname_channel_xml = None

            if channel == self.stitch_channel:
                xml_fname_orig = os_lib.join(
                    data_directory, channel_dir, channel_dir + ".xml"
                )
                dirname_solve_channel = os_lib.join(dirname_solve, channel_dir)
                os_lib.makedirs(dirname_solve_channel)
                xml_fname_solve = os_lib.join(dirname_solve_channel, channel_dir + ".xml")

                xml_data = os_lib.fopen(xml_fname_orig, "r").read()
                xml_data = terastitcher_xml.update_dir(
                    xml_data, os_lib.join(data_directory, f"CH_{channel}")
                )
                os_lib.fopen(xml_fname_solve, "w").write(xml_data)

                compute = (
                    channel == self.stitch_channel
                )  # Only do full computation on one channel.
                fname_channel_xml = self.initial_processing(xml_fname_solve, compute)
            
            return fname_channel_xml

    def initial_processing(self, fname_xml, compute):
        logger.debug("Running terastitcher: %s", fname_xml)

        base_cmd = ["terastitcher", "--noprogressbar", "--mdata_bin=/dev/null"]
        commands = [("import", ["--volin_plugin=TiledXY|3Dseries", "--imout_depth=16"])]
        if compute:
            dims = (
                "H",
                "V",
                "D",
            )  # order probably does not matter, but typical order in .bat file is x, y, z
            params = self.stitch_params[::-1]  # order is z, y, x
            stitch_params = ["--s%s=%d" % (d, p) for d, p in zip(dims, params)]
            commands.extend(
                [
                    (
                        "displcompute",
                        ["--imin_plugin=tiff3D", "--volin_plugin=TiledXY|3Dseries"]
                        + stitch_params,
                    ),
                    ("displproj", []),
                    ("displthres", [f"--threshold={self.threshold}"]),
                    ("placetiles", []),
                ]
            )

        prev_xml = fname_xml
        for stage, args in commands:
            logger.debug("Running terastitcher stage: %s", stage)
            stage_xml = fname_xml[:-4] + f"_{stage}.xml"

            cmd_list = (
                base_cmd
                + [f"--{stage}", f"--projin={prev_xml}", f"--projout={stage_xml}"]
                + args
            )
            env = None
            if stage == "displcompute":
                if self.use_gpu:
                    # Use standard command with USECUDA_X_NCC set.
                    env = os.environ.copy()
                    env["USECUDA_X_NCC"] = "1"
                else:
                    # Run on CPU in parallel using mpirun and Parastitcher instead of 'terastitcher --noprogressbar'
                    # Use all available CPUs
                    num_cpus = multiprocessing.cpu_count()
                    cmd_list = [
                        "mpirun",
                        "--use-hwthread-cpus",
                        "-n",
                        str(num_cpus),
                        "--allow-run-as-root",
                        "python",
                        "/usr/local/bin/Parastitcher.py",
                    ] + cmd_list[2:]
            command_lib.execute(cmd_list, env=env)
            prev_xml = stage_xml
        return prev_xml

    def full_stitch(self, dirname_stitched_tiff):
        xml_glob = os_lib.join(dirname_stitched_tiff, "*xml")
        xml_file = list(os_lib.glob(xml_glob))[
            0
        ]  # All XML files should give equivalent results.
        ref_sys, voxel_dims = terastitcher_xml.extract_coords(
            os_lib.fopen(xml_file, "r").read()
        )

        fname_stitch_import_xml = os_lib.join(dirname_stitched_tiff, "xml_import.xml")
        command_lib.execute(
            [
                "terastitcher",
                "--import",
                "--volin_plugin=MultiVolume",
                f"--volin={dirname_stitched_tiff}",
                f"--ref1={ref_sys[0]}",
                f"--ref2={ref_sys[1]}",
                f"--ref3={ref_sys[2]}",
                f"--vxl1={voxel_dims[0]}",
                f"--vxl2={voxel_dims[1]}",
                f"--vxl3={voxel_dims[2]}",
                f"--imin_channel={self.stitch_channel}",
            ]
        )

        depth, height, width = self.chunks

        # teraconverter_command = ["teraconverter"]
        teraconverter_command = [
            "mpirun",
            "-n",
            str(self.num_threads),
            "--allow-run-as-root",
            "--use-hwthread-cpus",
            "python",
            "/usr/local/bin/paraconverter.py",
        ]

        teraconverter_args = [
            "--sfmt=TIFF (unstitched, 3D)",
            "--dfmt=TIFF (tiled, 4D)",
            "--algorithm=NOBLEND"
            "--fixed_tiling",
            f"-s={fname_stitch_import_xml}",
            f"-d={dirname_stitched_tiff}",
            f"--height={height}",
            f"--width={width}",
            f"--depth={depth}",
            "--libtiff_uncompress"
        ]

        output = command_lib.execute(teraconverter_command + teraconverter_args)
        io_lib.write_text(
            os_lib.join(dirname_stitched_tiff, "teraconverter.txt"), "".join(output)
        )

        # Check the output for problems, since paraconverter does not fail properly.

        # Failures may leave directories starting with a 'V_'.
        leftover_dirs = os_lib.glob(os_lib.join(dirname_stitched_tiff, "V_*"))

        # Check the output for problems.
        memory_problem = False
        for line in output:
            if (
                "munmap_chunk(): invalid pointer" in line
                or "Aborted (core dumped)" in line
            ):
                memory_problem = True
                break

        if leftover_dirs or memory_problem:
            raise TerastitchError(
                "teraconverter failure. memory problem: %s leftover_dirs:%s"
                % (memory_problem, leftover_dirs)
            )


class LocalStitcher(Stitcher):
    """Implementation of Stitcher to run terastitcher on a machine with direct access to data."""

    @dask.delayed
    def stitch(self):
        dirname_stitched_solve = os_lib.join(self.worker_tmp, "stitched_solve")
        dirname_stitched_tiff = os_lib.join(self.worker_tmp, "stitched_tiff")
        if self.solve_only:
            placetiles = self.stitch_solve(
                self.tiff_directory, dirname_stitched_solve, dirname_stitched_tiff
            )
            return os_lib.fopen(placetiles, "r").read()
        else:
            return self.stitch_common(
                self.tiff_directory, dirname_stitched_solve, dirname_stitched_tiff
            )


class RemoteStitcher(Stitcher):
    """Implementation of Stitcher to run terastitcher on a remote machine which needs to copy data from Google Cloud."""

    @dask.delayed
    def stitch(self):
        with dir_context(basedir=self.worker_tmp, cleanup=not self.debug) as workdir:
            # Copy data files locally.
            dirname_raw_tiff = os_lib.join(workdir, "raw_tiff")
            dirname_stitched_solve = os_lib.join(workdir, "stitched_solve")
            dirname_stitched_tiff = os_lib.join(workdir, "stitched_tiff")

            os_lib.makedirs(dirname_raw_tiff)
            if self.solve_only:
                # only copy the data we need
                source_path = self.tiff_directory + f"/CH_{self.stitch_channel}"
            else:
                source_path = self.tiff_directory + "/*"
            command_lib.execute(
                [
                    "gsutil",
                    "-mq",
                    "cp",
                    "-r",
                    source_path,
                    dirname_raw_tiff,
                ]
            )
            if self.solve_only:
                placetiles = self.stitch_solve(
                    dirname_raw_tiff, dirname_stitched_solve, dirname_stitched_tiff
                )
                return os_lib.fopen(placetiles, "r").read()
            else:
                return self.stitch_common(
                    dirname_raw_tiff, dirname_stitched_solve, dirname_stitched_tiff
                )


def tiff_round(dirname, chunks, dtype):
    """Create dask array backed by terastitcher tiff files.

    The walking of the directory tree was empirically deduced by examination of data.

    Parameters
    ----------
    dirname : str
        Directory containing hierarchy of tiff files output by terastitcher.
    chunks : tuple of length 3
        The shape of tiff files.
    dtype : numpy dtype
        Type of data stored in tiff files.

    Returns
    -------
    data : da.Array
    """
    res_dir, shape_zyx = parse_res_dir(dirname)
    res_dir = os_lib.join(dirname, res_dir)

    channels = [c for c in sorted(os_lib.listdir(res_dir)) if c != "cmap.bin"]
    expected = [f"CH_{c}" for c in range(len(channels))]
    if channels != expected:
        raise TerastitchError(
            "Unexpected set of channel directories found in %s: %s"
            % (res_dir, channels)
        )

    remainders = shape_zyx % chunks
    expected_counts = np.ceil(np.array(shape_zyx) / chunks).astype(np.int64)

    ch_arrays = []
    for chn_name in channels:
        ch_dir = os_lib.join(res_dir, chn_name)
        curr_shape = list(chunks)
        y_dirs = [
            os_lib.join(ch_dir, f) for f in os_lib.listdir(ch_dir) if f != "mdata.bin"
        ]
        if len(y_dirs) != expected_counts[1]:
            raise TerastitchError(
                "Expected %s y-dirs, found: %s" % (expected_counts[1], y_dirs)
            )
        y_dirs = list(
            reversed(terastitcher_order(y_dirs))
        )  # Not sure why we need to reverse
        y_arrays = []
        for y_index, y_dir in enumerate(y_dirs):
            is_y_last = y_index == len(y_dirs) - 1
            curr_shape[1] = (
                remainders[1] if (is_y_last and remainders[1]) else chunks[1]
            )
            x_dirs = [os_lib.join(y_dir, f) for f in os_lib.listdir(y_dir)]
            if len(x_dirs) != expected_counts[2]:
                raise TerastitchError(
                    "Expected %s x-dirs, found: %s" % (expected_counts[2], x_dirs)
                )
            x_dirs = terastitcher_order(x_dirs)
            x_arrays = []
            for x_index, x_dir in enumerate(x_dirs):
                is_x_last = x_index == len(x_dirs) - 1
                curr_shape[2] = (
                    remainders[2] if (is_x_last and remainders[2]) else chunks[2]
                )
                z_files = [os_lib.join(x_dir, f) for f in os_lib.listdir(x_dir)]
                if len(z_files) != expected_counts[0]:
                    raise TerastitchError(
                        "Expected %s z-files, found: %s" % (expected_counts[0], z_files)
                    )
                z_files = terastitcher_order(z_files)
                z_arrays = []
                for z_index, filename in enumerate(z_files):
                    is_z_last = z_index == len(z_files) - 1
                    curr_shape[0] = (
                        remainders[0] if (is_z_last and remainders[0]) else chunks[0]
                    )
                    logger.debug(
                        "Expecting shape=%s from filename=%s", curr_shape, filename
                    )
                    delayed_image = dask.delayed(io_lib.read_tiff)(filename)
                    z_arrays.append(
                        da.from_delayed(delayed_image, dtype=dtype, shape=curr_shape)
                    )
                x_arrays.append(da.concatenate(z_arrays, axis=0))
            y_arrays.append(da.concatenate(x_arrays, axis=2))
        ch_arrays.append(da.concatenate(y_arrays, axis=1))

    full_chunks = (1,) + chunks
    return da.stack(ch_arrays).rechunk(full_chunks)


def parse_res_dir(dirname):
    res_dirs = [f for f in os_lib.listdir(dirname) if f.startswith("RES(")]
    if len(res_dirs) != 1:
        raise ValueError(
            "Expect exactly 1 resolution directory in %s, got: %s" % (dirname, res_dirs)
        )
    res_dir = res_dirs[0]
    match = RES_RE.search(res_dir)
    if not match:
        raise ValueError("Could not parse resolution directory: %s" % res_dir)
    return res_dir, np.array(match.group("z", "y", "x"), dtype=np.int64)


def terastitcher_order(dir_list):
    """Order a directory level created by terastitcher in increasing order for stacking.

    TIFF output from terastitcher creates nested y/x/z directories, with ranges of 6-digit numbers
    to indicate what datta is in a directory.
    """
    try:
        basenames = [os.path.basename(b) for b in dir_list]
        basenames = [os.path.splitext(b)[0] for b in basenames]

        def tera_str2int(val):
            index = val.find("-")
            if index >= 0:
                val = val[index:]
            return int(val)

        basenames = [b.split("_") for b in basenames]
        basenames = [[tera_str2int(p) for p in b] for b in basenames]

        basenames = sorted(enumerate(basenames), key=lambda x: x[1])

        result = [dir_list[b[0]] for b in basenames]
    except ValueError:
        logger.error("Could not correctly order dir_list: %s\n", "\n".join(dir_list))
        raise
    return result


def dir_context(basedir, cleanup=True):
    """Creates a temporary directory.  Used for remote workers, which keep temp copies of data during work."""
    os_lib.makedirs(basedir, exist_ok=True)
    if cleanup:
        return tempfile.TemporaryDirectory(
            dir=basedir
        )  # Yields a directory that will be deleted on leaving context.
    dtemp = tempfile.mkdtemp(dir=basedir)  # Creates directory.
    return contextlib.nullcontext(dtemp)  # Yields the passed-in argument - no cleanup.


def write_xml(dirname, basename, data):
    """Helper method to write xml for the given round in a specific directory."""
    os_lib.makedirs(dirname, exist_ok=True)
    fname = os_lib.join(dirname, basename + ".xml")
    with os_lib.fopen(fname, "w") as fout:
        fout.write(data)
    return fname
