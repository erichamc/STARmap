import json

import dask
import numpy as np
from jinja2 import Template

from starmap.utils import io_lib, os_lib

from . import common


def tiff_metadata(acquisition_path, acquisition_name):
    """Returns ImagingMetadata for a TIFF-format based round."""
    path = os_lib.join(acquisition_path, f"{acquisition_name}.imaging.json")
    metadata = json.load(os_lib.fopen(path, "r"))
    return _tiff_metadata(metadata)


def _tiff_metadata(mdata):
    dims = ["z", "y", "x"]
    shape = tuple(mdata["imaging"]["image_size_px"][d] for d in dims)
    resolution_nm = np.asarray(
        [mdata["imaging"]["voxel_dimensions_nm"][d] for d in dims]
    )
    step_size_error_um = np.asarray(
        [mdata["layout"]["step_size_error_um"][d] for d in dims]
    )
    step_size_um = np.asarray([mdata["layout"]["step_size_um"][d] for d in dims])

    optics = mdata["imaging"]["optics"]
    chns = mdata["channels"]
    filters = mdata["filters"]
    wavelengths_nm = [filters[c["filter"]]["wavelength_peak_nm"] for c in chns]

    return common.ImagingMetadata(
        layout=mdata["layout"]["ordering"],
        resolution=tuple(resolution_nm),
        shape=shape,
        num_channels=len(mdata["channels"]),
        dtype=mdata["imaging"]["data_type"],
        fov_len=4,
        stitch_params=tuple(1000 * step_size_error_um / resolution_nm),
        displacement=tuple(1000 * step_size_um / resolution_nm),
        objective_magnification=optics["objective_magnification"],
        index_of_refraction=optics["index_of_refraction"],
        numerical_aperture=optics["numerical_aperture"],
        wavelengths_nm=tuple(wavelengths_nm),
    )


def tiff_stack_prepare(
    acq_path,
    acq_name,
    round_prefix,
    layout,
    num_channels,
    resolution,
    dtype,
    displacement,
    path,
    fovs=None,
):
    """Copy a round of TIFF files for stitching, creating a stitching XML config per channel.

    Returns
    -------
    tasks: list of dask tasks
    """
    assert np.asarray(layout).shape[0] == 1

    bytes_per_chan = np.dtype(dtype).itemsize
    tasks = []
    for channel in range(num_channels):
        src_channel_path = os_lib.join(
            acq_path, "experimental", round_prefix, f"CH_{channel}"
        )
        dest_channel_path = os_lib.join(path, f"CH_{channel}")
        os_lib.makedirs(dest_channel_path)
        for z_slice in layout:
            for y_slice in z_slice:
                for fov in y_slice:
                    if fovs is not None and fov not in fovs:
                        continue
                    fov_str = str(fov).zfill(4)
                    src_path = os_lib.join(
                        src_channel_path,
                        f"{acq_name}_{round_prefix}_CH_{channel}_F{fov_str}.tiff",
                    )
                    dest_path = os_lib.join(dest_channel_path, f"F{fov_str}.tif")
                    task = dask.delayed(os_lib.copy)(src_path, dest_path)
                    tasks.append(task)

        xml_data = create_xml(
            layout[0],  # z-layout not supported yet
            displacement[1:],  # z-layout not supported yet
            resolution,
            bytes_per_chan,
        )
        xml_path = os_lib.join(dest_channel_path, f"CH_{channel}.xml")
        io_lib.write_text(xml_path, xml_data)

    return tasks


def create_xml(
    layout_yx,
    displacement_yx,
    resolution_zyx,
    bytes_per_chan,
):
    resolution_zyx = np.asarray(resolution_zyx) / 1000
    resolution_zyx[1] *= -1

    mech_displacement_yx_um = np.asarray(displacement_yx) * resolution_zyx[1:]

    layout_yx = np.asarray(layout_yx)
    size_yx = layout_yx.shape

    stack_list = []
    for row, row_fovs in enumerate(layout_yx):
        for col, fov in enumerate(row_fovs):
            idx_yx = (row, col)
            abs_yx = np.asarray(displacement_yx) * np.asarray(idx_yx)
            img_regex = f"F{fov:04}.tif"
            stack_list.append(dict(idx_yx=idx_yx, abs_yx=abs_yx, img_regex=img_regex))

    data = dict(
        size_yx=size_yx,
        resolution_zyx=resolution_zyx,
        bytes_per_chan=bytes_per_chan,
        mech_displacement_yx=mech_displacement_yx_um,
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
                <Stack ABS_D="0" ABS_H="{{ stack.abs_yx[1]|round|int }}" ABS_V="{{ stack.abs_yx[0]|round|int }}" COL="{{ stack.idx_yx[1]|round|int }}" ROW="{{ stack.idx_yx[0] }}" DIR_NAME="." IMG_REGEX="{{ stack.img_regex }}" N_BYTESxCHAN="{{ bytes_per_chan }}" N_CHANS="1" STITCHABLE="no">
                        <NORTH_displacements/>
                        <EAST_displacements/>
                        <SOUTH_displacements/>
                        <WEST_displacements/>
                </Stack>
                {% endfor %}
        </STACKS>
</TeraStitcher>
"""
