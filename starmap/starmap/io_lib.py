"""Reading and writing data files."""
import json
import logging
import tempfile

import imageio
import tifffile

from starmap import io

logger = logging.getLogger(__name__)


def write_text(path, data):
    with io.fopen(path, 'w') as outfile:
        outfile.write(data)


def read_json(path):
    """Read in a file containing a JSON object."""
    return json.load(io.fopen(path, 'r'))


def write_json(path, data):
    data = json.dumps(data, indent=4, sort_keys=True)
    with io.fopen(path, 'w') as json_file:
        json_file.write(data)


def write_binary(path, data):
    with io.fopen(path, 'wb') as binary_file:
        binary_file.write(data)


def read_tiff(path):
    if io.is_gcs(path):
        try:
            img_bytes = io.gcs().cat(path)
        except FileNotFoundError as error:  # Original error does not give filename, so rewrite it.
            raise FileNotFoundError('Could not open %s' % path) from error
        return imageio.core.asarray(imageio.volread(img_bytes, 'TIFF'))
    return tifffile.imread(path)


def write_tiff(path, arr, **kwargs):
    io.makedirs(io.dirname(path), exist_ok=True)
    if io.is_gcs(path):
        # # Writing a tiff involves seeking around, which GCS files cannot do.
        # # First dump to in-memory object, then stream that to the GCS file.
        # arr_tiff = BytesIO()
        # tifffile.imsave(arr_tiff, arr, **kwargs)
        # arr_tiff.seek(0)
        # with io.fopen(path, 'wb') as tiff_file:
        #     tiff_file.write(arr_tiff.read())
        with tempfile.TemporaryDirectory(dir='/workdir') as tmpdir:
            local_tiff_fname = io.join(tmpdir, 'local.tiff')
            tifffile.imsave(local_tiff_fname, arr, **kwargs)
            io.copy(local_tiff_fname, path)
    else:
        tifffile.imsave(path, arr, **kwargs)
