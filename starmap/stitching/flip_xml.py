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
import itertools
import logging
import numpy as np
import re
import string


def flip_file(fin, fout):
    with open(fin) as f:
        data = flip(f.read())
    with open(fout, 'w') as f:
        f.write(data)

def flip(data):
    logging.warning('Using hardcoded 4x3 pattern - get pattern from xml file directly!')
    mat_in = np.array([
        [11, 6, 5, 0],
        [10, 7, 4, 1],
        [9, 8, 3, 2],
    ])
    mat_out = np.flip(mat_in)  # Flips all axes.

    # Intermediate placeholder values for the filenames.  We need this for doing swaps.
    # 'aa', 'ab', 'ac', ..., 'zz'
    placeholders = [''.join(e) for e in itertools.product(string.ascii_lowercase, repeat=2)]

    # in_fov --> placeholder --> out_fov
    mapping = [(f'F{i:02}.ims', f'F{p}.ims', f'F{j:02}.ims')
               for i, p, j in zip(mat_in.ravel(), placeholders, mat_out.ravel())]

    for k, v, _ in mapping:
        data = data.replace(k, v)
    for _, k, v in mapping:
        data = data.replace(k, v)

    return data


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
