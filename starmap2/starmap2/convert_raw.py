"""Convert raw IMS files to parallelizable formats."""

import dask
import dask.array as da

from . import io


def convert_round(data_dir, dataset, round_name, cv_downsamples=0):
    ims_prefix = io.sm_join(data_dir, 'raw', dataset, round_name)
    fov_data_dct, resolution = read_round(ims_prefix)

    fov_max = max(fov_data_dct.keys())
    fov_padding = len(str(fov_max))

    tasks = []
    for fov, fov_data in fov_data_dct.items():
        fov_name = f'F{fov:0{fov_padding}d}'

        fov_data_zarr = fov_data.rechunk((-1, -1, 256, 256))
        zarr_path = io.sm_join(data_dir, 'processed', dataset, fov_name, 'raw_zarr')
        tasks_zarr = io.output_zarr(fov_data_zarr, zarr_path)

        fov_data_cv = fov_data.rechunk((-1, 32, 256, 256))
        cv_path = io.sm_join(data_dir, 'processed', dataset, fov_name, 'raw_cv')
        tasks_cv = io.output_cv(fov_data_cv, cv_path, resolution, 'image', cv_downsamples)

        tasks.append({'zarr': tasks_zarr, 'cv': tasks_cv})
    return tasks


def read_round(prefix):
    filenames = sorted(io.sm_glob(prefix + '_F*.ims'))
    resolution, shape, num_channels, dtype = io.ims_metadata(filenames[0])
    fov_data_dct = {}
    for filename in filenames:
        fov = int(filename.split('_')[-1][1:-4])  # Ends with 'xxxx_F123.ims'
        fov_data = []
        for chn in range(num_channels):
            group = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
            delayed = dask.delayed(io.read_hdf5)(filename, group, shape)
            arr = da.from_delayed(delayed, shape=shape, dtype=dtype)
            fov_data.append(arr)
        fov_data_dct = {fov: da.stack(fov_data)}
    return fov_data_dct, resolution
