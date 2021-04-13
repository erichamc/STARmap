"""Convert raw IMS files to parallelizable formats."""
import json
import logging
import re
import tempfile

import dask
import dask.array as da
import h5py
import numpy as np
import xarray as xr

from starmap import barcode, io, io_hdf5, io_lib, terastitcher_xml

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


def get_round_prefix_map(acq_path):
    dct = {}
    regex = r".*_round(?P<rnd>\d+)_?.done$"
    for fname in io.glob(io.join(acq_path, "*round*.done")):
        match = re.match(regex, fname)
        if match:
            rnd = int(match.group("rnd"))
            xml_fnames = io.glob(fname[:-5] + "_*.xml")
            if len(xml_fnames) != 1:
                raise ValueError("Could not find xml file for done file: %s" % fname)
            xml_fname = xml_fnames[0]
            dct[rnd] = io.basename(xml_fname[:-4])
    return dct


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


def extract_spacing(round_prefix):
    """Return 3-d origin of and 3-d spacing between the images in a round."""
    data = io.fopen(round_prefix + ".xml", "r").read()
    return terastitcher_xml.extract_spacing(data)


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
    data.data = data.data.rechunk((1, 1) + chunks, balance=True)
    return data


def read_round_adjacent(round_prefix, rnd, coords, layout, trim=None):
    """Read IMS files for a single round, returning data and metadata.

    Parameters
    ----------
    round_prefix : str
        Prefix (including absolute directory) for a round of data from the microscope.
    rnd : int
        Round number to associate to returned data array
    coords : map from str to list of str.
        A map of lists of encodings for each channel (e.g. names of nucleotides, dyes, stains)
    layout : nd.array
        A 3-d array with entries corresponding to FOV numbers.  Indicates how to layout
        the data from each FOV in the entire volume.  It is possible to only include a
        subset of data.  If None, use XML metadata to determine full, expected layout.
    trim : dct from str to int or 2-tuple of int
        Keys are dimensions (channel, z, y, x)
        Values are range to keep on a dimension.  A tuple indicates the start/end coordinates,
        while a single number indicates the end coordinate.

    Returns
    -------
    arr: xr.DataArray with dims (channel, z, y, x)
        Data array containing data from the round lain out according to layout
    """
    # Read the metadata once and use _read_fov, rather than using read_fov which would open metadata
    # for each fov.
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(round_prefix)

    if layout is None:
        layout = extract_layout(round_prefix)

    trim_sel = {}
    if trim:
        for dim, val in trim.items():
            trim_sel[dim] = slice(*val) if isinstance(val, tuple) else slice(val)

    def read_one(fov):
        data = _read_fov(
            round_prefix,
            rnd,
            coords,
            fov,
            resolution,
            shape,
            num_channels,
            dtype,
            fov_len,
        )
        if trim_sel:
            data = data[trim_sel]
        return data

    return read_round_by_fov(layout, read_one)


def read_round_by_fov(layout, read_fn):
    data_depths = []
    for depth in layout:
        data_rows = []
        for row in depth:
            data_row = xr.concat([read_fn(fov) for fov in row], dim="x")
            data_rows.append(data_row)
        data_depths.append(xr.concat(data_rows, dim="y"))
    return xr.concat(data_depths, dim="z")


def ims2tiff(
    round_prefix,
    num_channels,
    shape,
    fov_len,
    directory,
    color_zoom_xy=None,
    pixel_rescale_xy=None,
    pixel_step_z=None,
    fovs=None,
):
    """Convert a round of IMS files to a TIFF stack, with optional XY rescaling.

    Returns
    -------
    tasks: list of dask tasks
        Each task writes one channel from the IMS file to a 3d TIFF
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
                for channel in range(num_channels):
                    zoom_xy = None
                    if color_zoom_xy and channel in color_zoom_xy:
                        zoom_xy = color_zoom_xy[channel]
                    task = dask.delayed(convert_hdf5)(
                        hdf5_fname,
                        channel,
                        shape,
                        zoom_xy,
                        pixel_rescale_xy,
                        pixel_step_z,
                        directory,
                        basename,
                    )
                    tasks.append(task)

    xml_ims = io.fopen(round_prefix + ".xml", "r").read()
    for channel in range(num_channels):
        # Update the original IMS XML from the scope to point to single-channel
        # TIFF stacks, with the orientation flipped (due to some mismatch between
        # the microscope and terastitcher XML formats).
        xml_channel = terastitcher_xml.flip(xml_ims)
        xml_channel = terastitcher_xml.update_dir(
            xml_channel, io.join(directory, f"CH_{channel}")
        )
        xml_channel = terastitcher_xml.update_num_channels(xml_channel, 1)
        xml_tiff = terastitcher_xml.update_fields(
            xml_channel, mapping, mapvalue_is_filename=True
        )
        xml_fname = io.join(directory, f"CH_{channel}", f"CH_{channel}.xml")
        io.makedirs(io.dirname(xml_fname), exist_ok=True)
        io.fopen(xml_fname, "w").write(xml_tiff)

    return tasks


def convert_hdf5(
    fname, channel, shape, zoom_xy, pixel_rescale_xy, pixel_step_z, directory, basename
):
    import contextlib

    if io.is_local(fname):
        ctx = contextlib.nullcontext()
    else:
        ctx = tempfile.TemporaryDirectory(dir="/workdir")

    with ctx as tmpdir:
        if not io.is_local(fname):
            local_fname = io.join(tmpdir, "local.hdf5")
            io.copy(fname, local_fname)
        else:
            local_fname = fname

        group = f"DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data"
        data = io_hdf5.read_hdf5(
            fname, group, shape, zoom_xy, pixel_rescale_xy, pixel_step_z
        )
        tiff_fname = io.join(directory, f"CH_{channel}", basename)

        # TODO: Perhaps use this to io_lib.write_tiff
        if not io.is_local(tiff_fname):
            local_tiff_fname = io.join(tmpdir, "local.tiff")
            io_lib.write_tiff(local_tiff_fname, data, compression=("DEFLATE", 5))
            io.copy(local_tiff_fname, tiff_fname)
        else:
            io_lib.write_tiff(tiff_fname, data, compression=("DEFLATE", 5))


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


def read_fov(round_prefix, rnd, coords, fov):
    """Read a single FOV into a dask.Array with dims (round, channel, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(round_prefix)
    return _read_fov(
        round_prefix, rnd, coords, fov, resolution, shape, num_channels, dtype, fov_len
    )


def _read_fov(
    round_prefix, rnd, coords, fov, resolution, shape, num_channels, dtype, fov_len
):
    """Read a single IMS file into a dask.Array with dims (round, channel, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    arr = da.stack(
        [
            read_fov_channel(round_prefix, fov, shape, dtype, fov_len, chn)
            for chn in range(num_channels)
        ]
    )
    arr = arr[np.newaxis]  # Add round dimension
    arr = create_xarray(arr, rnd, coords, resolution)
    arr.attrs["round_prefix"] = round_prefix
    arr.attrs["fov"] = fov
    return arr


def read_fov_channel(round_prefix, fov, shape, dtype, fov_len, channel, scales_xy=None):
    if fov_len == 0:
        assert fov == 0, "FOV must be zero if single FOV collected"
        fov_str = ""
    else:
        fov_str = "_F" + str(fov).zfill(fov_len)
    filename = f"{round_prefix}{fov_str}.ims"
    group = f"DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data"
    delayed = dask.delayed(io_hdf5.read_hdf5)(filename, group, shape, scales_xy)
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
