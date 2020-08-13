"""Stitching library."""

from starmap import raw_data
from starmap import storage
from starmap import terastitch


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
        return terastitch.stitch_round(rnd_prefix, rnd, encoding, processed_dir, **kwargs)
    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(rnd_prefix, rnd, encoding, processed_dir, fov, chunks, overwrite=False):
    arr = raw_data.read_fov(rnd_prefix, rnd, encoding, fov)
    arr = arr.chunk(chunks)
    arr.attrs['processing'] = [{'name': 'stitch', 'algorithm': 'single_fov', 'fov': fov}]
    return storage.write_array(arr, processed_dir, overwrite)


def stitch_adjacent_round(rnd_prefix, rnd, encoding, processed_dir, chunks, layout=None, trim=None, overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    if trim:
        trim = {'z': trim[0], 'y': trim[1], 'x': trim[2]}

    arr = raw_data.read_round_adjacent(rnd_prefix, rnd, encoding, layout, trim)
    arr = arr.chunk(chunks)
    arr.attrs['processing'] = [{
        'name': 'stitch',
        'algorithm': 'adjacent',
        'layout': layout.tolist() if layout is not None else None,
        'trim': trim,
    }]
    return storage.write_array(arr, processed_dir, overwrite=overwrite)
