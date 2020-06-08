"""Stitching library."""

from starmap2 import raw_data
from starmap2 import storage
from starmap2 import terastitch

CHUNKS = {'volume': 1, 'z': 128, 'y': 512, 'x': 512}


def stitch_round(rnd_prefix, rnd, encoding, processed_dir, algorithm, **kwargs):
    # There are 3 different algorithms that use different parameters
    # The convention used here is that a 'None' argument implies that use of the default,
    # so it is safe to remove keys with values of 'None'.
    keys_del = [key for key in kwargs if kwargs[key] is None]
    for key in keys_del:
        del kwargs[key]

    if algorithm == 'single_fov':
        return stitch_single_fov_round(rnd_prefix, rnd, encoding, processed_dir, **kwargs)
    if algorithm == 'adjacent':
        return stitch_adjacent_round(rnd_prefix, rnd, encoding, processed_dir, **kwargs)
    if algorithm == 'terastitch':
        stitch_channel = kwargs['stitch_channel']
        if isinstance(stitch_channel, dict):
            kwargs['stitch_channel'] = stitch_channel[str(rnd)]
        return terastitch.stitch_round(rnd_prefix, rnd, encoding, processed_dir, chunks=CHUNKS, **kwargs)
    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(rnd_prefix, rnd, encoding, processed_dir, fov, overwrite=False):
    arr = raw_data.read_fov(rnd_prefix, rnd, encoding, fov)
    arr = arr.chunk(CHUNKS)
    arr.attrs['processing'] = [{'name': 'stitch', 'algorithm': 'single_fov', 'fov': fov}]
    return storage.write_array(arr, processed_dir, overwrite)


def stitch_adjacent_round(rnd_prefix,
                          rnd,
                          encoding,
                          processed_dir,
                          layout=None,
                          trim_channel=None,
                          trim_z=None,
                          trim_y=None,
                          trim_x=None,
                          overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    trim = {}
    if trim_channel:
        trim['channel'] = trim_channel
    if trim_z:
        trim['z'] = trim_z
    if trim_y:
        trim['y'] = trim_y
    if trim_x:
        trim['x'] = trim_x

    arr = raw_data.read_round_adjacent(rnd_prefix, rnd, encoding, layout, trim)
    arr = arr.chunk(CHUNKS)
    arr.attrs['processing'] = [{
        'name': 'stitch',
        'algorithm': 'adjacent',
        'layout': layout.tolist() if layout is not None else None,
        'trim': trim,
    }]
    return storage.write_array(arr, processed_dir, overwrite=overwrite)
