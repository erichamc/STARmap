import numpy as np
from jinja2 import Template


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
