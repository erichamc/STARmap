"""Convert raw IMS files to parallelizable formats."""

import re
from xml.etree import ElementTree

import dask
import dask.array as da
import h5py
import numpy as np
import xarray as xr

from . import io, io_lib

ALIGN_PARAMS_RE = re.compile(r'(--sH=\d+) (--sV=\d+) (--sD=\d+)')


class RawDataError(Exception):
    """Error occurred accessing raw dataset."""


class RawDataPath:
    """Object that standizes names of various raw data files."""
    def __init__(self, data_dir, round_names):
        """Initialize a dataset location and list of rounds."""
        self.data_dir = data_dir
        self.round_names = round_names

    def is_local(self):
        return io.is_local(self.data_dir)

    def dataset_prefix(self):
        """The directory name for a dataset."""
        return self.data_dir

    def fname_schema(self):
        """Filename of the dataset's file containing metadata about the rounds and encoding."""
        basename = io.basename(self.data_dir)
        fname_pattern = f'{basename}_*_config.json'
        pattern = io.join(self.data_dir, fname_pattern)
        files = io.glob(pattern)
        if len(files) != 1:
            raise RawDataError('Could not locate config json with pattern %s' % pattern)
        return files[0]

    def num_rounds(self):
        return len(self.round_names)

    def round_name(self, rnd):
        return self.round_names[rnd]

    def round_prefixes(self):
        return [self.round_prefix(round_name) for round_name in self.round_names]

    def round_prefix(self, round_name):
        return io.join(self.data_dir, round_name)

    def fname_xml(self, round_name):
        """Name of the XML metadata file for a single round of microscope output.

        The XML contains information about the number of channels, resolution, and tile layout.
        """
        return self.round_prefix(round_name) + '.xml'

    def fname_bat(self, round_name):
        """Name of the bat file produced for a single round of microscope data.

        The bat file is a Windows batch file with the FusionStitcher commands needed to stitch the
        round of images together.
        """
        return self.round_prefix(round_name) + '.bat'


def get_round_prefix_map(acq_path):
    dct = {}
    regex = r'.*_round(?P<rnd>\d+)_?.done$'
    for fname in io.glob(io.join(acq_path, '*round*.done')):
        match = re.match(regex, fname)
        if match:
            rnd = int(match.group('rnd'))
            xml_fname = io.glob(fname[:-5] + '_*.xml')[0]
            dct[rnd] = io.basename(xml_fname[:-4])
    return dct


def extract_layout(terastitcher_xml):
    """Return the layout of the fovs as a 3d numpy matrix, read from the XML metadata.

    StarMap datasets are imaged in a snake-like pattern and do not have any
    tiling in the z-dimension.  An example layout for a 4x3 image layout
    might look like:

    [[[0, 5, 6, 11],
      [1, 4, 7, 10],
      [2, 3, 8,  9]]]
    """
    xml = io.fopen(terastitcher_xml, 'r').read()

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


def read_round_adjacent(round_prefix, rnd, encoding, layout=None, trim=None):
    """Read IMS files for a single round, returning data and metadata.

    Parameters
    ----------
    round_prefix : str
        Prefix (including absolute directory) for a round of data from the microscope.
    rnd : int
        Round number to associate to returned data array
    encoding : list of str
        The encoding of each channel (e.g. names of nucleotides, dyes, stains)
    layout : nd.array
        A 3-d array with entries corresponding to FOV numbers.  Indicates how to layout
        the data from each FOV in the entire volume.  It is possible to only include a
        subset of data.  If None, use XML metadata to determine full, expected layout.
    trim : dct from str to int or 2-tuple of int
        Keys are dimensions (channel, z, y, x)
        Values are range to keep on a dimension.  A tuple indicates the start/end coordinates,
        while a single number indicates the end coordinate.

    Returns
    -------
    arr: xr.DataArray with dims (channel, z, y, x)
        Data array containing data from the round lain out according to layout
    """
    # Read the metadata once and use _read_fov, rather than using read_fov which would open metadata
    # for each fov.
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(round_prefix)

    if layout is None:
        layout = extract_layout(round_prefix + '.xml')

    trim_sel = {}
    if trim:
        for dim, val in trim.items():
            trim_sel[dim] = slice(*val) if isinstance(val, tuple) else slice(val)

    def read_one(fov):
        filename = round_prefix + f'_F{fov:0{fov_len}}.ims'
        data = _read_fov(filename, shape, num_channels, dtype, rnd, encoding, resolution)
        if trim_sel:
            data = data[trim_sel]
        return data

    arr = da.block([[[read_one(fov) for fov in row] for row in col] for col in layout])
    return create_xarray(arr, rnd, encoding, resolution)


def read_fov(round_prefix, rnd, encoding, fov):
    """Read a single FOV into a dask.Array with dims (chn, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    resolution, shape, num_channels, dtype, fov_len = ims_metadata(round_prefix)
    fov_name = f'F{fov:0{fov_len}d}'
    filename = round_prefix + '_' + fov_name + '.ims'
    return _read_fov(filename, shape, num_channels, dtype, rnd, encoding, resolution)


def _read_fov(filename, shape, num_channels, dtype, rnd, encoding, resolution):
    """Read a single IMS file into a dask.Array with dims (chn, z, y, x).

    The shape, num_channels, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    arr = da.stack([read_channel(filename, shape, chn, dtype) for chn in range(num_channels)])
    return create_xarray(arr, rnd, encoding, resolution)


def create_xarray(arr, rnd, encoding, resolution):
    assert len(encoding) == arr.shape[0], 'Encodings (%s) do not match # channels (%s)' % (encoding, arr.shape[0])
    dims = ['channel', 'z', 'y', 'x']
    coords = {name: range(size) for name, size in zip(dims, arr.shape)}
    coords['encoding'] = ('channel', encoding)
    arr = xr.DataArray(arr, coords=coords, dims=dims, attrs={'resolution': resolution}, name='image')
    arr = arr.expand_dims({'round': [rnd]})
    return arr.stack(volume=('round', 'channel')).transpose('volume', ...)


def read_channel(filename, shape, channel, dtype):
    """Read a single channel from an IMS file.

    The shape, channel, and dtype need to be known in advance, as the data is
    lazily loaded.
    """
    group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data'
    delayed = dask.delayed(io_lib.read_hdf5)(filename, group, shape)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)


def ims_metadata(prefix):
    """Returns resolution, shape, num_channels and dtype for a round."""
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
