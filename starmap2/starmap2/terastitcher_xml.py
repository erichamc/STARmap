# This library provides utilities for reading and manipulating the XML files output by the microscope
# which give the layout of the FOVs in z-y-x space.
#

import logging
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


def extract_layout(terastitcher_xml, output_data=False):
    """Return the layout of the fields as a 2d numpy matrix"""
    root = ElementTree.fromstring(terastitcher_xml)
    dims = root.find('dimensions')
    ncols = int(dims.attrib['stack_columns'])
    nrows = int(dims.attrib['stack_rows'])
    nslices = int(dims.attrib['stack_slices'])
    assert nslices == -1

    if output_data:
        matrix = np.full((nrows, ncols), None, dtype=object)
    else:
        matrix = np.full((nrows, ncols), -1, dtype=np.int)

    stacks = root.find('STACKS')
    for stack in stacks:
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        col = int(stack.attrib['COL'])
        row = int(stack.attrib['ROW'])
        if output_data:
            abs_h = int(stack.attrib['ABS_H'])
            abs_v = int(stack.attrib['ABS_V'])
            data = {
                'filename': img,
                'x_offset': abs_h,
                'y_offset': abs_v,
            }
            matrix[row, col] = data
        else:
            field = int(field_search.group('field'))
            matrix[row, col] = field
    return matrix


def update_fields(terastitcher_xml, mapping):
    """Remap the image field names."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find('STACKS')
    format_len = None
    for stack in stacks:
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        field_str = field_search.group('field')
        if not format_len:
            format_len = len(field_str)
        elif format_len != len(field_str):
            raise ValueError(
                'Padded field-of-views have differing lengths (i.e. "001" vs "02"): expected length: %s, found image: %s'
                % (format_len, img))
        field = int(field_str)
        new_field = mapping[field]
        stack.attrib['IMG_REGEX'] = img.replace(f'_F{field:0{format_len}}.ims', f'_F{new_field:0{format_len}}.ims')
    return ElementTree.tostring(root).decode('utf-8')


def update_tiff_and_channel_name(terastitcher_xml, chn_name):
    """Change ims files to tif and use the desired channel name."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find('STACKS')
    for stack in stacks:
        stack.attrib['IMG_REGEX'] = stack.attrib['IMG_REGEX'].replace('.ims', f'_{chn_name}.tif')
    return ElementTree.tostring(root).decode('utf-8')


def update_channel(terastitcher_xml, channel):
    """Change channels."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find('STACKS')
    for stack in stacks:
        img = stack.attrib['IMG_REGEX']
        new_img = re.sub(r'_(F\d+)_.*.tif$', f'_\\1_C{channel}.tif', img)
        stack.attrib['IMG_REGEX'] = new_img
    return ElementTree.tostring(root).decode('utf-8')


def update_num_channels(terastitcher_xml, num_channels):
    """Update the number of channels in each stack."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks = root.find('STACKS')
    for stack in stacks:
        stack.attrib['N_CHANS'] = str(num_channels)
    return ElementTree.tostring(root).decode('utf-8')


def update_dir(terastitcher_xml, dirname):
    """Update the base directory for the image stacks."""
    root = ElementTree.fromstring(terastitcher_xml)
    stacks_dir = root.find('stacks_dir')
    stacks_dir.attrib['value'] = dirname
    return ElementTree.tostring(root).decode('utf-8')
