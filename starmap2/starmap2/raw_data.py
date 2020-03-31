"""Convert raw IMS files to parallelizable formats."""

import json
import re
from xml.etree import ElementTree

import dask
import dask.array as da
import h5py
import numpy as np

from . import io
from . import io_lib

ALIGN_PARAMS_RE = re.compile(r'(--sH=\d+) (--sV=\d+) (--sD=\d+)')


class RawDataError(Exception):
    """Error occurred accessing raw dataset."""


def dataset_prefix(data_dir, dataset):
    """The directory name for a dataset."""
    return io.join(data_dir, 'raw', dataset)


def round_prefix(data_dir, dataset, round_name):
    """The file prefix for one round of a dataset."""
    return io.join(data_dir, 'raw', dataset, round_name)


def extract_layout(data_dir, dataset, round_name):
    """Return the layout of the fovs as a 3d numpy matrix, read from the XML metadata.

    StarMap datasets are imaged in a snake-like pattern and do not have any
    tiling in the z-dimension.  An example layout for a 4x3 image layout
    might look like:

    [[[0, 5, 6, 11],
      [1, 4, 7, 10],
      [2, 3, 8,  9]]]
    """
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


def read_schema(data_dir, dataset, prefix=None):
    """Read the dataset schema JSON file.

    The schema file has information about what each round was imaging (combinatorial StarMap,
    sequential StarMap, stains, etc.), and specifically what each channel was measuring.
    """
    basename = dataset
    if prefix:
        basename += f'_{prefix}'
    basename += '_schema.json'
    fname = io.join(dataset_prefix(data_dir, dataset), basename)
    return json.load(io.fopen(fname, 'r'))


def fname_xml(data_dir, dataset, round_name):
    """Name of the XML metadata file for a single round of microscope output.

    The XML contains information about the number of channels, resolution, and tile layout.
    """
    return round_prefix(data_dir, dataset, round_name) + '.xml'


def fname_bat(data_dir, dataset, round_name):
    """Name of the bat file produced for a single round of microscope data.

    The bat file is a Windows batch file with the FusionStitcher commands needed to stitch the
    round of images together.
    """
    return round_prefix(data_dir, dataset, round_name) + '.bat'


def read_xml(data_dir, dataset, round_name):
    """Read the XML metadata file into a string for a single round of microscope output.

    The XML contains information about the number of channels, resolution, and tile layout.
    """
    fname = fname_xml(data_dir, dataset, round_name)
    return io.fopen(fname, 'r').read()


def read_stack(data_dir, dataset, round_names_dct):
    """Read all IMS files for the specified rounds, returning data and metadata.

    Returns:
      Dictionary from round key to a dictionary from fov to dask.Array with dims (chn, z, y, x).
      Resolution as the z, y, x pixel size in nanometers.
      The length of the FOV integer strings in the IMS filenames (e.g. "round_F045.ims" has length 3)
    """
    data_dct = {}
    resolution = None
    fov_len = None
    for rnd, round_name in round_names_dct.items():
        fov_dct, resolution, fov_len = read_round(data_dir, dataset, round_name)
        data_dct[rnd] = fov_dct
    return data_dct, resolution, fov_len


def read_round(data_dir, dataset, round_name):
    """Read IMS files for a single round, returning data and metadata.

    Returns:
      Data as a dictionary of fov to dask.Array with dims (chn, z, y, x).
      Resolution as the z, y, x pixel size in nanometers.
      The length of the FOV integer strings in the IMS filenames (e.g. "round_F045.ims" has length 3)
    """
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(data_dir, dataset, round_name)
    pattern = round_prefix(data_dir, dataset, round_name) + '_F*.ims'
    filenames = io.glob(pattern)
    fov_dct = {}
    for filename in filenames:
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', filename)
        field = int(field_search.group('field'))
        fov_dct[field] = _read_fov(filename, shape, num_channels, dtype)
    return fov_dct, resolution, fov_len


def read_fov(data_dir, dataset, shape, num_channels, dtype, round_name, fov_name):
    """Read a single FOV into a dask.Array with dims (chn, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    filename = round_prefix(data_dir, dataset, round_name) + '_' + fov_name + '.ims'
    return _read_fov(filename, shape, num_channels, dtype)


def _read_fov(filename, shape, num_channels, dtype):
    """Read a single IMS file into a dask.Array with dims (chn, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    return da.stack([read_channel(filename, shape, chn, dtype) for chn in range(num_channels)])


def read_channel(filename, shape, channel, dtype):
    """Read a single channel from an IMS file.

    The shape, channel, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data'
    delayed = dask.delayed(io_lib.read_hdf5)(filename, group, shape)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)


def ims_metadata(data_dir, dataset, round_name):
    """Returns resolution, shape, num_channels and dtype for a round."""
    prefix = round_prefix(data_dir, dataset, round_name)
    pattern = prefix + '_F*.ims'
    filenames = io.glob(pattern)
    if not filenames:
        raise RawDataError('Was not able to locate FOV from %s' % pattern)

    match = re.search(r'_F(?P<fov>\d+)\.ims', filenames[0])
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


def stitch_params(fname):
    """Parses the BAT file produced by the microscope to find the expected stitching overlap in pixels."""
    with io.fopen(fname, 'r') as bat_file:
        for line in bat_file:
            match = ALIGN_PARAMS_RE.search(line)
            if match:
                return list(match.groups())
    raise RawDataError('Did not find "--sH=x --sV=y --sD=z" alignment params in %s' % fname)
