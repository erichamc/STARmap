"""Convert raw IMS files to parallelizable formats."""

import dask
import dask.array as da

from . import io
from . import storage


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
    filenames = sorted(io.sm_glob(pattern))
    return da.stack([_read_fov(fname, shape, num_channels, dtype) for fname in filenames])


def read_fov(data_dir, dataset, shape, num_channels, dtype, round_name, fov_name):
    filename = io.sm_join(data_dir, 'raw', dataset, round_name + '_' + fov_name + '.ims')
    return _read_fov(filename, shape, num_channels, dtype)


def _read_fov(filename, shape, num_channels, dtype):
    return da.stack([read_channel(filename, chn, shape, dtype) for chn in range(num_channels)])


def read_channel(filename, chn, shape, dtype):
    group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
    delayed = dask.delayed(storage.read_hdf5)(filename, group, shape)
    return da.from_delayed(delayed, shape=shape, dtype=dtype)
