"""Stitching library."""

import dask.array as da
import numpy as np

from starmap2 import raw_data
from starmap2 import storage
from starmap2 import terastitch


def stitch_round(rnd_prefix, rnd, processed_dir, algorithm, **kwargs):
    if algorithm == 'single_fov':
        return stitch_single_fov_round(rnd_prefix, rnd, processed_dir, **kwargs)
    elif algorithm == 'adjacent':
        return stitch_adjacent_round(rnd_prefix, rnd, processed_dir, **kwargs)
    elif algorithm == 'terastitch':
        return terastitch.stitch_round(rnd_prefix, rnd, processed_dir, **kwargs)

    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(rnd_prefix, rnd, processed_dir, fov, overwrite=False):
    resolution, _, _, _, _ = raw_data.ims_metadata(rnd_prefix)
    data = raw_data.read_fov(rnd_prefix, fov)
    storage.write_stitch_round(data, rnd, resolution, processed_dir, overwrite)


def stitch_adjacent_round(rnd_prefix, rnd, processed_dir, layout, overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    if not isinstance(layout, np.ndarray):
        layout = np.array(layout)

    resolution, _, _, _, _ = raw_data.ims_metadata(rnd_prefix)

    data_dct, _ = raw_data.read_round(rnd_prefix)
    data = da.block([[[data_dct[fov] for fov in row] for row in col] for col in layout])
    storage.write_stitch_round(data, rnd, resolution, processed_dir, overwrite)
