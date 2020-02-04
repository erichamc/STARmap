# The XML files output by the microscope seem to have flipped coordinates for
# where the FOVs should be in x-y space.   This utility rewrites the files
# after flipping the filenames to the correct order expected by terastitcher.
#
# Example layout in XML file:
# 11 6 5 0
# 10 7 4 1
#  9 8 3 2
#
# Expected layout:
# 2 3 8  9
# 1 4 7 10
# 0 5 6 11

import argparse
import logging
import re
from xml.etree import ElementTree

import numpy as np


def flip_file(fin, fout):
    with open(fin) as f:
        data = flip(f.read())
    with open(fout, 'w') as f:
        f.write(data)


def flip(data):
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
    format_len = len(str(max(mapping)))
    for stack in stacks:
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        field = int(field_search.group('field'))
        new_field = mapping[field]
        stack.attrib['IMG_REGEX'] = img.replace(f'_F{field:0{format_len}}.ims', f'_F{new_field:0{format_len}}.ims')
    return ElementTree.tostring(root).decode('utf-8')


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    parser = argparse.ArgumentParser(description='Fix-up the microscope XML files')
    group = parser.add_argument_group('Required named arguments')
    group.add_argument('--input', type=str, help='Name of existing XML filename that needs flipping')
    group.add_argument('--output', type=str, help='Name of output XML filename with flipped traversal')
    args = parser.parse_args()

    flip_file(args.input, args.output)
