"""Convert raw IMS files to parallelizable formats."""

import re
from xml.etree import ElementTree
import dask
import dask.array as da
import h5py
import numpy as np

from . import io
from . import io_lib

ALIGN_PARAMS_RE = re.compile(r'--sH=\d+ --sV=\d+ --sD=\d+')


def dataset_prefix(data_dir, dataset):
    return io.join(data_dir, 'raw', dataset)


def round_prefix(data_dir, dataset, round_name):
    return io.join(data_dir, 'raw', dataset, round_name)


def extract_layout(data_dir, dataset, round_name):
    """Return the layout of the fovs as a 3d numpy matrix"""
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


def fname_xml(data_dir, dataset, round_name):
    return round_prefix(data_dir, dataset, round_name) + '.xml'


def fname_bat(data_dir, dataset, round_name):
    return round_prefix(data_dir, dataset, round_name) + '.bat'


def read_xml(data_dir, dataset, round_name):
    fname = fname_xml(data_dir, dataset, round_name)
    return io.fopen(fname, 'r').read()


def read_stack(data_dir, dataset, round_names_dct):
    """Read raw IMS files, return a dct whose values are round data with dims=(fov, chn, z, y, x)."""
    # Extract image metadata from one file.
    round_name = sorted(round_names_dct.values())[0]
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(data_dir, dataset, round_name)
    data_dct = {
        rnd: read_round(data_dir, dataset, shape, num_channels, dtype, rname)
        for rnd, rname in round_names_dct.items()
    }
    return data_dct, resolution, fov_len


def read_round(data_dir, dataset, shape, num_channels, dtype, round_name):
    pattern = round_prefix(data_dir, dataset, round_name) + '_F*.ims'
    filenames = io.glob(pattern)
    fov_dct = {}
    for filename in filenames:
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', filename)
        field = int(field_search.group('field'))
        fov_dct[field] = _read_fov(filename, shape, num_channels, dtype)
    return fov_dct


def read_fov(data_dir, dataset, shape, num_channels, dtype, round_name, fov_name):
    filename = round_prefix(data_dir, dataset, round_name) + '_' + fov_name + '.ims'
    return _read_fov(filename, shape, num_channels, dtype)


def _read_fov(filename, shape, num_channels, dtype):
    return da.stack([read_channel(filename, chn, shape, dtype) for chn in range(num_channels)])


def read_channel(filename, chn, shape, dtype):
    group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
    delayed = dask.delayed(io_lib.read_hdf5)(filename, group, shape)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)


def ims_metadata(data_dir, dataset, round_name):
    """Returns resolution, shape, num_channels and dtype for a round."""
    prefix = round_prefix(data_dir, dataset, round_name)
    # Not sure how many 0's are in the filename.
    pattern = prefix + '_F0*.ims'
    filenames = [f for f in io.glob(pattern) if re.search(r'F0+\.ims$', f)]
    if len(filenames) != 1:
        raise RuntimeError('Was not able to locate first FOV from %s:\n%s' % (pattern, filenames))

    match = re.search(r'_F(?P<fov>0+)\.ims', filenames[0])
    fov_len = len(match.group('fov'))

    with io.fopen(filenames[0], 'rb') as afile:
        with h5py.File(afile, 'r') as h5f:
            resolution = []
            shape = []
            metadata = h5f['DataSetInfo/Image']
            for dim_index, dim_name in zip([2, 1, 0], ['Z', 'Y', 'X']):
                ext_max = float(metadata.attrs['ExtMax%d' % dim_index].tostring())
                ext_min = float(metadata.attrs['ExtMin%d' % dim_index].tostring())
                extent = ext_max - ext_min
                pixels = int(metadata.attrs[dim_name].tostring())
                shape.append(pixels)
                resolution.append(round(1000 * extent / pixels))

            info = h5f['DataSetInfo']
            num_channels = 0
            while True:
                if f'Channel {num_channels}' not in info:
                    break
                num_channels += 1

            dtype = h5f['DataSet/ResolutionLevel 0/TimePoint 0/Channel 0/Data'].dtype

            return resolution, shape, num_channels, dtype, fov_len


def stitch_metadata(data_dir, dataset, round_name):
    fname_bat = round_prefix(data_dir, dataset, round_name) + '.bat'
    with io.fopen(fname_bat, 'r') as bat_file:
        for line in bat_file:
            match = ALIGN_PARAMS_RE.search(line)
            if match:
                return match.group(0)
    raise RuntimeError('Did not find "--sH=x --sV=y --sD=z" alignment params in %s' % fname_bat)
