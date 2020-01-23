"""Convert raw IMS files to parallelizable formats."""

import re
from xml.etree import ElementTree
import dask
import dask.array as da
import numpy as np

from . import io
from . import storage


def extract_layout(data_dir, dataset, round_name):
    """Return the layout of the fovs as a 3d numpy matrix"""
    xml_fname = io.sm_join(data_dir, 'raw', dataset, round_name + '.xml')
    with io.sm_open(xml_fname, 'r') as xml_file:
        xml = xml_file.read()
    xml = read_xml(data_dir, dataset, round_name)

    root = ElementTree.fromstring(xml)
    dims = root.find('dimensions')
    ncols = int(dims.attrib['stack_columns'])
    nrows = int(dims.attrib['stack_rows'])
    nslices = int(dims.attrib['stack_slices'])
    assert nslices == -1

    matrix = np.full((nrows, ncols), -1, dtype=np.int)

    stacks = root.find('STACKS')
    for stack in stacks:
        col = int(stack.attrib['COL'])
        row = int(stack.attrib['ROW'])
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        field = int(field_search.group('field'))
        matrix[row, col] = field
    return np.expand_dims(np.flip(matrix), 0)  # Add z-axis


def read_xml(data_dir, dataset, round_name):
    fname = io.sm_join(data_dir, 'raw', dataset, round_name + '.xml')
    return io.sm_open(fname, 'r').read()


def read_stack(data_dir, dataset, round_names_dct):
    """Read raw IMS files, return a dct whose values are round data with dims=(fov, chn, z, y, x)."""
    # Extract image metadata from one file.
    round_name = list(round_names_dct.values())[0]
    pattern = io.sm_join(data_dir, 'raw', dataset, round_name + '_F*.ims')
    filenames = sorted(io.sm_glob(pattern))
    resolution, shape, num_channels, dtype = storage.ims_metadata(filenames[0])
    data_dct = {
        rnd: read_round(data_dir, dataset, shape, num_channels, dtype, rname)
        for rnd, rname in round_names_dct.items()
    }
    return data_dct, resolution


def read_round(data_dir, dataset, shape, num_channels, dtype, round_name):
    pattern = io.sm_join(data_dir, 'raw', dataset, round_name + '_F*.ims')
    filenames = io.sm_glob(pattern)
    fov_dct = {}
    for filename in filenames:
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', filename)
        field = int(field_search.group('field'))
        fov_dct[field] = _read_fov(filename, shape, num_channels, dtype)
    return fov_dct


def read_fov(data_dir, dataset, shape, num_channels, dtype, round_name, fov_name):
    filename = io.sm_join(data_dir, 'raw', dataset, round_name + '_' + fov_name + '.ims')
    return _read_fov(filename, shape, num_channels, dtype)


def _read_fov(filename, shape, num_channels, dtype):
    return da.stack([read_channel(filename, chn, shape, dtype) for chn in range(num_channels)])


def read_channel(filename, chn, shape, dtype):
    group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
    delayed = dask.delayed(storage.read_hdf5)(filename, group, shape)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)
