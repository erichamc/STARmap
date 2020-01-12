"""Convert raw IMS files to parallelizable formats."""

import dask
import dask.array as da

from . import io


def convert_round(data_dir, dataset, round_name, cv_downsamples=0):
    ims_prefix = io.sm_join(data_dir, 'raw', dataset, round_name)
    fovs, resolution = read_round(ims_prefix)

    tasks = []
    for fov in fovs:
        fov = fov.rechunk((-1, 32, 256, 256))
        zarr_path = io.sm_join(data_dir, 'processed', dataset, 'raw_zarr')
        tasks_zarr = io.output_zarr(fov, zarr_path)

        cv_path = io.sm_join(data_dir, 'processed', dataset, 'raw_cv')
        tasks_cv = io.output_cv(fov, cv_path, resolution, 'image', cv_downsamples)

        tasks.append({'zarr': tasks_zarr, 'cv': tasks_cv})
    return tasks


def read_round(prefix):
    filenames = sorted(io.sm_glob(prefix + '_F*.ims'))
    resolution, shape, num_channels, dtype = io.ims_metadata(filenames[0])

    fovs = []
    for filename in filenames:
        fov = []
        for chn in range(num_channels):
            group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
            delayed = dask.delayed(io.read_hdf5)(filename, group, shape)
            arr = da.from_delayed(delayed, shape=shape, dtype=dtype)
            fov.append(arr)
        fov = da.stack(fov)
        fovs.append(fov)
    return fovs, resolution
