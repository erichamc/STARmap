import dask
import numpy as np

from starmap import storage
from starmap.utils import os_lib


def tiff_stack_prepare(
    acq_path,
    round_prefix,
    layout,
    num_channels,
    resolution,
    dtype,
    displacement,
    path,
    fovs=None,
):
    """Copy a round of TIFF files, creating a stitching XML file per channel.

    Returns
    -------
    tasks: list of dask tasks
    """
    assert np.asarray(layout).shape[0] == 1

    bytes_per_chan = np.dtype(dtype).itemsize
    tasks = []
    for channel in range(num_channels):
        src_channel_path = os_lib.join(
            acq_path, "experimental", round_prefix, f"CH_{channel}"
        )
        dest_channel_path = os_lib.join(path, f"CH_{channel}")
        for z_slice in layout:
            for y_slice in z_slice:
                for fov in y_slice:
                    if fovs is not None and fov not in fovs:
                        continue
                    fov_str = str(fov).zfill(5)
                    src_path = os_lib.join(src_channel_path, f"F{fov_str}.tif")
                    dest_path = os_lib.join(dest_channel_path, f"F{fov_str}.tif")
                    task = dask.delayed(os_lib.copy)(src_path, dest_path)
                    tasks.append(task)

        storage.create_xml(
            dest_channel_path,
            layout[0],  # z-layout not supported yet
            displacement[1:],  # z-layout not supported yet
            resolution,
            num_channels,
            bytes_per_chan,
        )

    return tasks
