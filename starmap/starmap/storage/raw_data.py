"""Convert raw IMS files to parallelizable formats."""
import json
import logging
import re

import dask
import dask.array as da
import h5py
import numpy as np
import tifffile
import xarray as xr

from starmap import io, io_lib, utils

from . import barcode, terastitcher_xml

logger = logging.getLogger(__name__)


class RawDataError(Exception):
    """Error occurred accessing raw dataset."""


def get_config(data_dir, acquisition_name):
    fname_pattern = f"{acquisition_name}_*_config.json"
    pattern = io.join(data_dir, fname_pattern)
    files = io.glob(pattern)
    if not files:
        raise RawDataError("Missing config files for %s" % fname_pattern)
    schemas = [json.load(io.fopen(f, "r")) for f in files]
    full_schema = combine_schemas(schemas)
    if full_schema is None:
        logger.info("Schema not complete")
        return None
    return barcode.normalize_schema(full_schema)


def combine_schemas(schemas):
    mappings = {}
    keys_to_verify = ["dibase_to_fluor", "fluor_to_channel", "gene_to_barcode"]
    for key in keys_to_verify:
        if key in schemas[0]["mappings"]:
            mapping_0 = schemas[0]["mappings"][key]
            for schema in schemas[1:]:
                mapping = schema["mappings"][key]
                if mapping != mapping_0:
                    raise RawDataError(
                        "Schema mapping mismatch for %s: %s vs %s"
                        % (key, mapping, mapping_0)
                    )
            mappings[key] = mapping_0

    all_rounds = {}
    for schema in schemas:
        rounds = schema["rounds"]
        overlap = set(all_rounds) & set(rounds)
        if overlap:
            raise RawDataError("Found overlapping rounds in schema: %s" % str(overlap))
        all_rounds.update(rounds)

    return {"mappings": mappings, "rounds": all_rounds}


def extract_layout(round_prefix):
    """Return the layout of the fovs as a 3d numpy matrix, read from the XML metadata.

    StarMap datasets are imaged in a snake-like pattern and do not have any
    tiling in the z-dimension.  An example layout for a 4x3 image layout
    might look like:

    [[[0, 5, 6, 11],
      [1, 4, 7, 10],
      [2, 3, 8,  9]]]
    """
    data = io.fopen(round_prefix + ".xml", "r").read()
    matrix = terastitcher_xml.extract_layout(data)
    matrix = np.flip(
        matrix
    )  # Microscope writes out matrix flipped, so we need to correct it.
    return np.expand_dims(matrix, 0).tolist()  # Add z-axis


def read_round_adjacent_tiff(
    tiff_path,
    resolution,
    shape,
    num_channels,
    dtype,
    fov_len,
    rnd,
    coords,
    chunks,
    min_chunk_um,
    layout,
    trim=None,
):
    trim_sel = {}
    if trim:
        for dim, val in trim.items():
            trim_sel[dim] = slice(*val) if isinstance(val, tuple) else slice(val)

    def read_one(fov):
        data = read_fov_tiff(
            tiff_path, fov, resolution, shape, num_channels, dtype, fov_len, rnd, coords
        )
        if trim_sel:
            data = data[trim_sel]
        return data

    data = read_round_by_fov(layout, read_one)
    data = data.chunk((1, 1) + chunks)
    return utils.trim_small_chunks(data, resolution, min_chunk_um)


def read_round_by_fov(layout, read_fn):
    data_depths = []
    for depth in layout:
        data_rows = []
        for row in depth:
            data_row = xr.concat([read_fn(fov) for fov in row], dim="x")
            data_rows.append(data_row)
        data_depths.append(xr.concat(data_rows, dim="y"))
    return xr.concat(data_depths, dim="z")


def ims_to_tiff_stack(round_prefix, num_channels, shape, fov_len, path, fovs=None):
    """Convert a round of IMS files to a TIFF stack.

    Returns
    -------
    tasks: list of dask tasks
        Each task writes all the channels from one FOV.
    """
    tasks = []
    layout = extract_layout(round_prefix)
    mapping = {}
    for z_slice in layout:
        for y_slice in z_slice:
            for fov in y_slice:
                fov_str = str(fov).zfill(fov_len)
                basename = f"F{fov_str}.tif"
                mapping[fov] = basename
                if fovs is not None and fov not in fovs:
                    continue
                if fov_len > 0:
                    hdf5_fname = round_prefix + f"_F{fov_str}.ims"
                else:
                    hdf5_fname = round_prefix + ".ims"

                task = dask.delayed(convert_hdf5)(
                    hdf5_fname, num_channels, shape, path, basename
                )
                tasks.append(task)

    xml_ims = io.fopen(round_prefix + ".xml", "r").read()
    for channel in range(num_channels):
        # Update the original IMS XML from the scope to point to single-channel
        # TIFF stacks, with the orientation flipped (due to some mismatch between
        # the microscope and terastitcher XML formats).
        xml_channel = terastitcher_xml.flip(xml_ims)
        xml_channel = terastitcher_xml.update_dir(
            xml_channel, io.join(path, f"CH_{channel}")
        )
        xml_channel = terastitcher_xml.update_num_channels(xml_channel, 1)
        xml_tiff = terastitcher_xml.update_fields(
            xml_channel, mapping, mapvalue_is_filename=True
        )
        xml_fname = io.join(path, f"CH_{channel}", f"CH_{channel}.xml")
        io.makedirs(io.dirname(xml_fname), exist_ok=True)
        io.fopen(xml_fname, "w").write(xml_tiff)

    return tasks


def convert_hdf5(h5_path, num_channels, shape, tiff_path, basename):
    if io.is_local(h5_path):
        import contextlib

        ctx = contextlib.nullcontext()
    else:
        import tempfile

        ctx = tempfile.TemporaryDirectory(dir="/workdir")

    with ctx as tmpdir:
        if io.is_local(h5_path):
            local_h5_path = h5_path
        else:
            local_h5_path = io.join(tmpdir, "local.h5")
            io.gcs().get_file(h5_path, local_h5_path)

        for channel in range(num_channels):
            group = f"DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data"
            with h5py.File(local_h5_path, "r") as h5file:
                arr = h5file[group]
                arr = arr[: shape[0], : shape[1], : shape[2]]
            if io.is_local(tiff_path):
                local_tiff_path = io.join(tiff_path, f"CH_{channel}", basename)
                io.makedirs(io.dirname(local_tiff_path), exist_ok=True)
            else:
                local_tiff_path = io.join(tmpdir, f"CH_{channel}", basename)
            local_tiff_path.parent.mkdir(parents=True, exist_ok=True)
            tifffile.imsave(local_tiff_path, arr, compression=("DEFLATE", 5))

        if not io.is_local(tiff_path):
            io.gcs().put(tmpdir, tiff_path, recursive=True)


def read_fov_tiff(
    tiff_path, fov, resolution, shape, num_channels, dtype, fov_len, rnd, coords
):
    arr = da.stack(
        [
            read_fov_channel_tiff(tiff_path, fov, shape, dtype, fov_len, chn)
            for chn in range(num_channels)
        ]
    )
    arr = arr[np.newaxis]  # Add round dimension
    return create_xarray(arr, rnd, coords, resolution)


def read_fov_channel_tiff(tiff_path, fov, shape, dtype, fov_len, channel):
    if fov_len == 0:
        fov_str = "F0"
    else:
        fov_str = "F" + str(fov).zfill(fov_len)
    filename = io.join(tiff_path, f"CH_{channel}", f"{fov_str}.tif")
    delayed = dask.delayed(io_lib.read_tiff)(filename)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)


def create_xarray(arr, rnd, channel_coords, resolution):
    if arr.ndim != 5:
        raise ValueError("Array should be 5-d, but has shape %s" % str(arr.shape))
    if arr.shape[0] != 1:
        raise ValueError(
            "Array should have single round as first dimension, but has shape: %s"
            % str(arr.shape)
        )
    dims = ["round", "channel", "z", "y", "x"]

    coords = {
        "round": [rnd],
        "channel": range(arr.shape[1]),
        "z": range(arr.shape[2]),
        "y": range(arr.shape[3]),
        "x": range(arr.shape[4]),
    }
    for name, values in channel_coords.items():
        if len(values) != arr.shape[1]:
            raise ValueError(
                'Encoding "%s" has values "%s" do not match # channels (%d)'
                % (name, values, arr.shape[1])
            )
        coords[name] = ("channel", values)
    return xr.DataArray(
        arr, coords=coords, dims=dims, attrs={"resolution": resolution}, name="image"
    )


def ims_metadata(prefix):
    """Returns resolution, shape, num_channels and dtype for a round."""
    pattern = prefix + "_F*.ims"
    filenames = io.glob(pattern)
    if filenames:
        filename = filenames[0]
        match = re.search(r"_F(?P<fov>\d+)\.ims", filename)
        fov_len = len(match.group("fov"))
    else:
        filename = prefix + ".ims"
        if io.exists(filename):
            fov_len = 0
        else:
            raise RawDataError("Was not able to locate FOV for %s" % prefix)

    xml_data = io.fopen(prefix + ".xml", "r").read()
    resolution = terastitcher_xml.extract_resolution(xml_data)

    with io.fopen(filename, "rb") as afile:
        with h5py.File(afile, "r") as h5f:
            dtype = h5f["DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data"].dtype
            shape = []
            metadata = h5f["DataSetInfo/Image"]
            for dim_name in ["Z", "Y", "X"]:
                pixels = int(metadata.attrs[dim_name].tobytes())
                shape.append(pixels)

            info = h5f["DataSetInfo"]
            num_channels = 0
            while True:
                if f"Channel {num_channels}" not in info:
                    break
                num_channels += 1

    return resolution, tuple(shape), num_channels, dtype.str, fov_len


ALIGN_PARAMS_RE = re.compile(r"--sH=(?P<x>\d+) --sV=(?P<y>\d+) --sD=(?P<z>\d+)")


def stitch_params(round_prefix):
    """Parses the BAT file produced by the microscope to find the expected stitching overlap in pixels."""
    with io.fopen(round_prefix + ".bat", "r") as bat_file:
        try:
            params = _stitch_params(bat_file)
        except RawDataError as err:
            raise RawDataError(
                "Cannot extra params from prefix %s" % round_prefix
            ) from err
    return tuple(int(p) for p in params)


def _stitch_params(bat_file):
    for line in bat_file:
        match = ALIGN_PARAMS_RE.search(line)
        if match:
            dct = match.groupdict()
            return tuple(int(dct[d]) for d in ["z", "y", "x"])
    raise RawDataError('Did not find "--sH=x --sV=y --sD=z" alignment params')
