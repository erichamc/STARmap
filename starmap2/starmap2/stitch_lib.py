"""Stitching library."""

from starmap2 import raw_data
from starmap2 import storage
from starmap2 import terastitch

CHUNKS = {'volume': 1, 'z': 128, 'y': 512, 'x': 512}


def stitch_round(rnd_prefix, rnd, encoding, processed_dir, algorithm, **kwargs):
    if algorithm == 'single_fov':
        return stitch_single_fov_round(rnd_prefix, rnd, encoding, processed_dir, **kwargs)
    if algorithm == 'adjacent':
        return stitch_adjacent_round(rnd_prefix, rnd, encoding, processed_dir, **kwargs)
    if algorithm == 'terastitch':
        dct = kwargs['stitch_channels_dct']
        stitch_channel = dct[str(rnd)]
        del kwargs['stitch_channels_dct']
        return terastitch.stitch_round(rnd_prefix,
                                       rnd,
                                       encoding,
                                       processed_dir,
                                       stitch_channel=stitch_channel,
                                       chunks=CHUNKS,
                                       **kwargs)
    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(rnd_prefix, rnd, encoding, processed_dir, fov, overwrite=False):
    arr = raw_data.read_fov(rnd_prefix, rnd, encoding, fov)
    arr = arr.chunk(CHUNKS)
    arr.attrs['processing'] = [{'name': 'stitch', 'algorithm': 'single_fov', 'fov': fov}]
    return storage.write_array(arr, processed_dir, overwrite)


def stitch_adjacent_round(rnd_prefix, rnd, encoding, processed_dir, layout=None, overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    arr = raw_data.read_round_adjacent(rnd_prefix, rnd, encoding, layout)
    arr = arr.chunk(CHUNKS)
    arr.attrs['processing'] = [{
        'name': 'stitch',
        'algorithm': 'adjacent',
        'layout': layout.tolist() if layout is not None else None
    }]
    return storage.write_array(arr, processed_dir, overwrite)
