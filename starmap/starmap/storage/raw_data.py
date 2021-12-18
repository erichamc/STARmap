"""Convert raw IMS files to parallelizable formats."""
import json
import logging
import re

import dask
import dask.array as da
import h5py
import numpy as np

from starmap.utils import io_lib, os_lib

from . import barcode, common, terastitcher_xml

logger = logging.getLogger(__name__)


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

    return common.ImagingMetadata(
        layout=layout,
        resolution=resolution,
        shape=tuple(shape),
        num_channels=num_channels,
        dtype=dtype.str,
        fov_len=fov_len,
        stitch_params=stitch_params,
        displacement=None,
        objective_magnification=None,
        index_of_refraction=None,
        numerical_aperture=None,
        wavelengths_nm=None,
    )


ALIGN_PARAMS_RE = re.compile(r"--sH=(?P<x>\d+) --sV=(?P<y>\d+) --sD=(?P<z>\d+)")


def _stitch_params(bat_file):
    for line in bat_file:
        match = ALIGN_PARAMS_RE.search(line)
        if match:
            dct = match.groupdict()
            return tuple(int(dct[d]) for d in ["z", "y", "x"])
    raise RawDataError('Did not find "--sH=x --sV=y --sD=z" alignment params')
