"""Stitching library."""

from starmap import raw_data
from starmap import storage
from starmap import terastitch


def stitch_round(tiff_path, metadata, rnd, encoding, processed_dir, algorithm, chunks, **kwargs):
    if not (isinstance(chunks, tuple) and len(chunks) == 3):
        raise ValueError('chunks must be a tuple of length 3')

    # There are 3 different algorithms that use different parameters
    # The convention used here is that a 'None' argument implies that use of the default,
    # so it is safe to remove keys with values of 'None'.
    keys_del = [key for key in kwargs if kwargs[key] is None]
    for key in keys_del:
        del kwargs[key]

    if algorithm == 'single_fov':
        chunks = {'round': 1, 'channel': 1, 'z': chunks[0], 'y': chunks[1], 'x': chunks[2]}
        return stitch_single_fov_round(tiff_path, metadata, rnd, encoding, processed_dir, chunks, **kwargs)
    if algorithm == 'adjacent':
        chunks = {'round': 1, 'channel': 1, 'z': chunks[0], 'y': chunks[1], 'x': chunks[2]}
        return stitch_adjacent_round(tiff_path, metadata, rnd, encoding, processed_dir, chunks, **kwargs)
    if algorithm == 'terastitch':
        stitch_channel = kwargs['stitch_channel']
        if isinstance(stitch_channel, dict):
            kwargs['stitch_channel'] = stitch_channel[str(rnd)]
        return terastitch.stitch_round(tiff_path, metadata, rnd, encoding, processed_dir, chunks, **kwargs)
    raise ValueError('Unknown stitch algorithm: %s' % algorithm)


def stitch_single_fov_round(tiff_path,
                            metadata,
                            rnd,
                            encoding,
                            processed_dir,
                            chunks,
                            fov,
                            stitch_params=None,
                            overwrite=False):
    arr = raw_data.read_fov_tiff(tiff_path, fov, metadata, rnd, encoding)
    arr = arr.chunk(chunks)
    arr.attrs['processing'] = [{'name': 'stitch', 'algorithm': 'single_fov', 'fov': fov}]
    return storage.write_array(arr, processed_dir, overwrite)


def stitch_adjacent_round(tiff_path,
                          metadata,
                          rnd,
                          encoding,
                          processed_dir,
                          chunks,
                          layout=None,
                          trim=None,
                          stitch_params=None,
                          overwrite=False):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    if trim:
        if not (isinstance(trim, tuple) and len(trim) == 3):
            raise ValueError('If specified, trim must be a tuple of length 3')
        trim = {'z': trim[0], 'y': trim[1], 'x': trim[2]}

    arr = raw_data.read_round_adjacent_tiff(tiff_path, metadata, rnd, encoding, layout, trim)
    arr = arr.chunk(chunks)
    arr.attrs['processing'] = [{
        'name': 'stitch',
        'algorithm': 'adjacent',
        'layout': layout.tolist() if layout is not None else None,
        'trim': trim,
    }]
    return storage.write_array(arr, processed_dir, overwrite=overwrite)
