"""Utilities for manipulating XML files output by the microscope that give the layout of the FOVs in z-y-x space."""
import re
from xml.etree import ElementTree

import numpy as np


def flip(data):
    """Alter layout from microscope-output to what terastitcher expects.

    Example layout in XML file:
    11 6 5 0
    10 7 4 1
     9 8 3 2

    Expected layout:
    2 3 8  9
    1 4 7 10
    0 5 6 11

    Args:
      data: string of xml data
    """
    mat_in = extract_layout(data)
    mat_out = np.flip(mat_in)  # Flips all axes.
    mapping = {i: j for i, j in zip(mat_in.ravel(), mat_out.ravel())}
    return update_fields(data, mapping)


def extract_coords(data):
    """Return the signed reference coordinate system and voxel dimensions."""
    root = ElementTree.fromstring(data)

    ref_sys_el = root.find("ref_sys")
    ref_sys = [int(ref_sys_el.attrib[f"ref{k}"]) for k in [1, 2, 3]]

    vxl_dims_el = root.find("voxel_dims")
    vxl_dims_dct = {k: float(vxl_dims_el.attrib[k]) for k in ["V", "H", "D"]}

    dim_map = {1: "H", 2: "V", 3: "D"}
    vxl_dims = []
    for ref in ref_sys:
        key = dim_map[abs(ref)]
        vxl_dims.append(vxl_dims_dct[key])
    return ref_sys, vxl_dims


def extract_layout(data, is_tif=False):
    """Return the layout of the fields as a 2d numpy matrix"""
    root = ElementTree.fromstring(data)
    dims = root.find("dimensions")
    ncols = int(dims.attrib["stack_columns"])
    nrows = int(dims.attrib["stack_rows"])
    nslices = int(dims.attrib["stack_slices"])
    #assert nslices == -1

    matrix = np.full((1, nrows, ncols), -1, dtype=np.int64)

    stacks = root.find("STACKS")
    if len(stacks) == 1:
        matrix[0, 0, 0] = 0
    else:
        for stack in stacks:
            img = stack.attrib["IMG_REGEX"]
            if is_tif:
                field_search = re.search(r"F(?P<field>\d+)\.tif$", img)
            else:
                field_search = re.search(r"_F(?P<field>\d+)\.ims$", img)
            col = int(stack.attrib["COL"])
            row = int(stack.attrib["ROW"])
            field = int(field_search.group("field"))
            matrix[0, row, col] = field
    return matrix

def get_priority(fov, layout):
    """Return whether a given FOV was obtained before its neighbors (top, bottom, left, right).
    Handle only 2D layouts for now.
    """
    
    layout = np.squeeze(layout)
    # get idx of fov in layout
    idx = np.squeeze(np.array(np.where(layout==fov)))

    if idx[0]==0:
        top = True
    else:
        top = fov < layout[idx[0]-1, idx[1]]
        
    if idx[0]==(layout.shape[0]-1):
        bottom = True
    else:
        bottom = fov < layout[idx[0]+1, idx[1]]
    
    if idx[1]==0:
        left = True
    else:
        left = fov < layout[idx[0], idx[1]-1]
        
    if idx[1]==(layout.shape[1]-1):
        right = True
    else:
        right = fov < layout[idx[0], idx[1]+1]
        
    return {"top": top, "bottom": bottom, "left": left, "right": right}
    

def get_abs_position(data):
    root = ElementTree.fromstring(data)
    stacks = root.find("STACKS")
    positions = {}
    for stack in stacks:
        img = stack.attrib["IMG_REGEX"]
        field_search = re.search(r"F(?P<field>\d+)\.tif$", img)
        y_pos = int(stack.attrib["ABS_V"])
        x_pos = int(stack.attrib["ABS_H"])
        field = str(int(field_search.group("field")))
        positions[field] = np.array([y_pos, x_pos]).astype(np.float32)
    return positions

def get_priority_bounds(data, layout, fov_shape=(2048, 2048)):
    root = ElementTree.fromstring(data)
    stacks = root.find("STACKS")
    priority_bounds = {}
    for stack in stacks:
        img = stack.attrib["IMG_REGEX"]
        field_search = re.search(r"F(?P<field>\d+)\.tif$", img)
        y_pos = int(stack.attrib["ABS_V"])
        x_pos = int(stack.attrib["ABS_H"])
        field = int(field_search.group("field"))
        priority = get_priority(field, layout)
        bounds = {}
        if priority['top']:
            bounds['top'] = 0
        else:
            bounds['top'] = fov_shape[0]+int(stack.find("NORTH_displacements")[0].find("V").attrib["displ"])
        if priority['bottom']:
            bounds['bottom'] = fov_shape[0]
        else:
            bounds['bottom'] = int(stack.find("SOUTH_displacements")[0].find("V").attrib["displ"])
        if priority['left']:
            bounds['left'] = 0
        else:
            bounds['left'] = fov_shape[1]+int(stack.find("WEST_displacements")[0].find("H").attrib["displ"])
        if priority['right']:
            bounds['right'] = fov_shape[1]
        else:
            bounds['right'] = int(stack.find("EAST_displacements")[0].find("H").attrib["displ"])
        
        priority_bounds[str(field)] = bounds
    return priority_bounds


def extract_resolution(data):
    """Return the 3-d resolution in nm."""
    root = ElementTree.fromstring(data)

    origin = root.find("voxel_dims")
    origin = [origin.attrib[v] for v in ["D", "V", "H"]]
    convert = lambda x: int(
        1000 * abs(float(x))
    )  # Convert micron float-based string to nanometers
    return tuple(map(convert, origin))


def update_fields(terastitcher_xml, mapping, mapvalue_is_filename=False):
    """Remap the image field names."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find("STACKS")
    if len(stacks) > 1:
        format_len = None
        for stack in stacks:
            img = stack.attrib["IMG_REGEX"]
            field_search = re.search(r"_F(?P<field>\d+)\.ims$", img)
            field_str = field_search.group("field")
            if not format_len:
                format_len = len(field_str)
            elif format_len != len(field_str):
                raise ValueError(
                    'Padded FOV numbers have differing lengths (i.e. "001" vs "02"): expected: %s, found: %s'
                    % (format_len, img)
                )
            field = int(field_str)
            new_field = mapping[field]
            if mapvalue_is_filename:
                stack.attrib["IMG_REGEX"] = new_field
            else:
                stack.attrib["IMG_REGEX"] = img.replace(
                    f"_F{field:0{format_len}}.ims", f"_F{new_field:0{format_len}}.ims"
                )
    return ElementTree.tostring(root).decode("utf-8")


def update_tiff_and_channel_name(terastitcher_xml, chn_name):
    """Change ims files to tif and use the desired channel name."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find("STACKS")
    for stack in stacks:
        stack.attrib["IMG_REGEX"] = stack.attrib["IMG_REGEX"].replace(
            ".ims", f"_{chn_name}.tif"
        )
    return ElementTree.tostring(root).decode("utf-8")


def update_channel(terastitcher_xml, channel):
    """Change channels."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find("STACKS")
    for stack in stacks:
        img = stack.attrib["IMG_REGEX"]
        new_img = re.sub(r"_(F\d+)_.*.tif$", f"_\\1_C{channel}.tif", img)
        stack.attrib["IMG_REGEX"] = new_img
    return ElementTree.tostring(root).decode("utf-8")


def update_num_channels(terastitcher_xml, num_channels):
    """Update the number of channels in each stack."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find("STACKS")
    for stack in stacks:
        stack.attrib["N_CHANS"] = str(num_channels)
    return ElementTree.tostring(root).decode("utf-8")


def update_dir(terastitcher_xml, dirname):
    """Update the base directory for the image stacks."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks_dir = root.find("stacks_dir")
    stacks_dir.attrib["value"] = dirname
    return ElementTree.tostring(root).decode("utf-8")

def copy_solution(terastitcher_xml, terastitcher_solution):
    """Copies the STACKS data from terastitcher_solution to terastitcher_xml ."""
    root = ElementTree.fromstring(terastitcher_xml)
    solution_root = ElementTree.fromstring(terastitcher_solution)
    stacks = root.find("STACKS")
    solution_stacks = solution_root.find("STACKS")
    for i in range(len(stacks)):
        stacks[i] = solution_stacks[i]
    return ElementTree.tostring(root).decode("utf-8")
