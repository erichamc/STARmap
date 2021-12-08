"""Convert raw IMS files to parallelizable formats."""
import collections
import json
import logging
import re

import dask
import dask.array as da
import h5py
import numpy as np
from jinja2 import Template

from starmap.utils import io_lib, os_lib

from . import barcode, terastitcher_xml

logger = logging.getLogger(__name__)

ImagingMetadata = collections.namedtuple(
    "ImagingMetadata",
    [
        "layout",
        "resolution",
        "shape",
        "num_channels",
        "dtype",
        "fov_len",
        "stitch_params",
        "displacement",
    ],
)


class RawDataError(Exception):
    """Error occurred accessing raw dataset."""


def get_config(data_dir, acquisition_name):
    fname_pattern = f"{acquisition_name}_*_config.json"
    pattern = os_lib.join(data_dir, fname_pattern)
    files = os_lib.glob(pattern)
    if not files:
        raise RawDataError("Missing config files for %s" % fname_pattern)
    schemas = [json.load(os_lib.fopen(f, "r")) for f in files]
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
    data = os_lib.fopen(round_prefix + ".xml", "r").read()
    matrix = terastitcher_xml.extract_layout(data)
    # Microscope writes out matrix flipped, so we need to correct it.
    matrix = np.flip(matrix)
    return matrix.tolist()


def read_round_adjacent_tiff(
    tiff_path,
    shape,
    num_channels,
    dtype,
    fov_len,
    chunks,
    layout,
    trim=None,
):
    layout = np.asarray(layout)

    data = []
    for chn in range(num_channels):
        data_chn = np.empty(layout.shape, dtype=object)
        for d_idx, depth in enumerate(layout):
            for r_idx, row in enumerate(depth):
                for f_idx, fov in enumerate(row):
                    data_tiff = read_tiff(tiff_path, fov, shape, dtype, fov_len, chn)
                    if trim:
                        data_tiff = data_tiff[trim]
                    data_chn[d_idx, r_idx, f_idx] = data_tiff
        data_chn = da.block(data_chn.tolist())
        data.append(data_chn.rechunk(chunks))
    return da.stack(data)


def read_tiff(tiff_path, fov, shape, dtype, fov_len, channel):
    if fov_len == 0:
        fov_str = "F0"
    else:
        fov_str = "F" + str(fov).zfill(fov_len)
    filename = os_lib.join(tiff_path, f"CH_{channel}", f"{fov_str}.tif")
    delayed = dask.delayed(io_lib.read_tiff)(filename)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)


def tiff_metadata(acquisition_path, acquisition_name):
    """Returns ImagingMetadata for a TIFF-format based round."""
    path = os_lib.join(acquisition_path, f"{acquisition_name}.imaging.json")
    metadata = json.load(os_lib.fopen(path, "r"))
    return _tiff_metadata(metadata)


def _tiff_metadata(mdata):
    dims = ["z", "y", "x"]
    shape = tuple(mdata["imaging"]["image_size_px"][d] for d in dims)
    resolution_nm = np.asarray(mdata["imaging"]["voxel_dimensions_nm"][d] for d in dims)
    step_size_error_um = np.asarray(
        mdata["layout"]["step_size_error_um"][d] for d in dims
    )
    step_size_um = np.asarray(mdata["layout"]["step_size_eum"][d] for d in dims)
    return ImagingMetadata(
        layout=mdata["layout"]["ordering"],
        resolution=tuple(resolution_nm),
        shape=shape,
        num_channels=len(mdata["channels"]),
        dtype=mdata["imaging"]["data_type"],
        fov_len=5,
        stitch_params=tuple(1000 * step_size_error_um / resolution_nm),
        displacement=tuple(1000 * step_size_um / resolution_nm),
    )


def ims_metadata(acquisition_path, round_prefix):
    """Returns ImagingMetadata for a given IMS-format based round."""
    full_prefix = os_lib.join(acquisition_path, round_prefix)
    pattern = full_prefix + "_F*.ims"
    filenames = os_lib.glob(pattern)
    if filenames:
        filename = filenames[0]
        match = re.search(r"_F(?P<fov>\d+)\.ims", filename)
        fov_len = len(match.group("fov"))
    else:
        filename = full_prefix + ".ims"
        if os_lib.exists(filename):
            fov_len = 0
        else:
            raise RawDataError("Was not able to locate FOV for %s" % full_prefix)

    xml_data = os_lib.fopen(full_prefix + ".xml", "r").read()
    resolution = terastitcher_xml.extract_resolution(xml_data)
    layout = terastitcher_xml.extract_layout(xml_data).tolist()

    with os_lib.fopen(filename, "rb") as afile:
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

    with os_lib.fopen(full_prefix + ".bat", "r") as bat_file:
        try:
            params = _stitch_params(bat_file)
        except RawDataError as err:
            msg = "Cannot extra params from prefix %s" % round_prefix
            raise RawDataError(msg) from err
    stitch_params = tuple(int(p) for p in params)

    displacement = (0, 0, 0)  # Not used in IMS data.
    return ImagingMetadata(
        layout,
        resolution,
        tuple(shape),
        num_channels,
        dtype.str,
        fov_len,
        stitch_params,
        displacement,
    )


ALIGN_PARAMS_RE = re.compile(r"--sH=(?P<x>\d+) --sV=(?P<y>\d+) --sD=(?P<z>\d+)")


def _stitch_params(bat_file):
    for line in bat_file:
        match = ALIGN_PARAMS_RE.search(line)
        if match:
            dct = match.groupdict()
            return tuple(int(dct[d]) for d in ["z", "y", "x"])
    raise RawDataError('Did not find "--sH=x --sV=y --sD=z" alignment params')


def create_xml(
    prefix,
    layout_yx,
    displacement_yx,
    resolution_zyx,
    n_chans=5,
    bytes_per_chan=2,
    mech_displacement_yx=(0, 0),
):
    resolution_zyx = np.asarray(resolution_zyx) / 1000
    resolution_zyx[1] *= -1

    layout_yx = np.asarray(layout_yx)
    size_yx = layout_yx.shape

    stack_list = []
    for row, row_fovs in enumerate(layout_yx):
        for col, fov in enumerate(row_fovs):
            idx_yx = (row, col)
            abs_yx = np.asarray(displacement_yx) * np.asarray(idx_yx)
            img_regex = f"{prefix}_F{fov:05}.ims"
            stack_list.append(dict(idx_yx=idx_yx, abs_yx=abs_yx, img_regex=img_regex))

    data = dict(
        size_yx=size_yx,
        resolution_zyx=resolution_zyx,
        n_chans=n_chans,
        bytes_per_chan=bytes_per_chan,
        mech_displacement_yx=mech_displacement_yx,
        stack_list=stack_list,
    )
    return Template(TERASTITCHER_TEMPLATE).render(data)


TERASTITCHER_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<TeraStitcher volume_format="TiledXY|3Dseries">
        <stacks_dir value="."/>
        <ref_sys ref1="-2" ref2="1" ref3="3"/>
        <voxel_dims D="{{ "%.2f"|format(resolution_zyx[0]) }}" H="{{ "%0.2f"|format(resolution_zyx[2]) }}" V="{{ "%.2f"|format(resolution_zyx[1]) }}"/>
        <origin D="0.0" H="0.0" V="0.0"/>
        <mechanical_displacements H="{{ "%.1f"|format(mech_displacement_yx[1]) }}" V="{{ "%.1f"|format(mech_displacement_yx[0])  }}"/>
        <dimensions stack_columns="{{ size_yx[1] }}" stack_rows="{{ size_yx[0] }}" stack_slices="-1"/>
        <subimage resolution="0" timepoint="0"/>
        <STACKS>
                {% for stack in stack_list %}
                <Stack ABS_D="0" ABS_H="{{ stack.abs_yx[1] }}" ABS_V="{{ stack.abs_yx[0] }}" COL="{{ stack.idx_yx[1] }}" ROW="{{ stack.idx_yx[0] }}" DIR_NAME="." IMG_REGEX="{{ stack.img_regex }}" N_BYTESxCHAN="{{ bytes_per_chan }}" N_CHANS="{{ n_chans }}" STITCHABLE="no">
                        <NORTH_displacements/>
                        <EAST_displacements/>
                        <SOUTH_displacements/>
                        <WEST_displacements/>
                </Stack>
                {% endfor %}
        </STACKS>
</TeraStitcher>
"""
