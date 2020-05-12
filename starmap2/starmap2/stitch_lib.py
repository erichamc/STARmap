"""Stitching library."""

from starmap2 import raw_data
from starmap2 import storage
from starmap2 import terastitch


def stitch_round(rnd_prefix, rnd, processed_dir, algorithm, **kwargs):
    if algorithm == 'single_fov':
        return stitch_single_fov_round(rnd_prefix, rnd, processed_dir, **kwargs)
    if algorithm == 'adjacent':
        return stitch_adjacent_round(rnd_prefix, rnd, processed_dir, **kwargs)
    if algorithm == 'terastitch':
        dct = kwargs['stitch_channels_dct']
        kwargs['stitch_channel'] = dct[str(rnd)]
        del kwargs['stitch_channels_dct']
        return terastitch.stitch_round(rnd_prefix, rnd, processed_dir, **kwargs)
    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(rnd_prefix, rnd, processed_dir, fov, overwrite=False):
    data = raw_data.read_fov(rnd_prefix, rnd, fov)
    return storage.write_stitch_round(data, processed_dir, overwrite)


def stitch_adjacent_round(rnd_prefix, rnd, processed_dir, layout, overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    arr = raw_data.read_round_adjacent(rnd_prefix, rnd, layout)
    return storage.write_stitch_round(arr, processed_dir, overwrite)
