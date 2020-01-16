"""Convert raw IMS files to parallelizable formats."""

import dask
import dask.array as da

from . import io
from . import storage


def read_xml(data_dir, dataset, round_name):
    fname = io.sm_join(data_dir, 'raw', dataset, round_name + '.xml')
    return io.sm_open(fname, 'r').read()


def read_round(data_dir, dataset, round_name):
    pattern = io.sm_join(data_dir, 'raw', dataset, round_name + '_F*.ims')
    filenames = sorted(io.sm_glob(pattern))
    resolution, shape, num_channels, dtype = storage.ims_metadata(filenames[0])
    fov_data_dct = {}
    for filename in filenames:
        fov = int(filename.split('_')[-1][1:-4])  # Ends with 'xxxx_F123.ims'
        fov_data = []
        for chn in range(num_channels):
            group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
            delayed = dask.delayed(storage.read_hdf5)(filename, group, shape)
            arr = da.from_delayed(delayed, shape=shape, dtype=dtype)
            fov_data.append(arr)
        fov_data_dct[fov] = da.stack(fov_data)
    return fov_data_dct, resolution


def write_round(fov_data_dct, resolution, data_dir, dataset, rnd, cv_downsamples):
    tasks = []
    for fov, fov_data in fov_data_dct.items():
        tasks_zarr = storage.write_dataset_zarr(fov_data, data_dir, dataset, 'raw', rnd, fov)
        tasks_cv = storage.write_dataset_cv(fov_data, resolution, data_dir, dataset, 'raw', rnd, fov, cv_downsamples)
        tasks.append({'zarr': tasks_zarr, 'cv': tasks_cv})
    return tasks
