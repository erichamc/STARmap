"""Reading and writing data files."""

from io import BytesIO
import json
import logging

import imageio
import tifffile

from starmap import io

logger = logging.getLogger(__name__)


def read_json(path):
    """Read in a file containing a JSON object."""
    return json.load(io.fopen(path, 'r'))


def read_tiff(path):
    if io.is_gcs(path):
        try:
            img_bytes = io.gcs().cat(path)
        except FileNotFoundError as error:  # Original error does not give filename, so rewrite it.
            raise FileNotFoundError('Could not open %s' % path) from error
        return imageio.core.asarray(imageio.volread(img_bytes, 'TIFF'))
    return tifffile.imread(path)


def write_tiff(path, arr, compress=None):
    io.makedirs(io.dirname(path), exist_ok=True)
    if io.is_gcs(path):
        # Writing a tiff involves seeking around, which GCS files cannot do.
        # First dump to in-memory object, then stream that to the GCS file.
        arr_tiff = BytesIO()
        tifffile.imsave(arr_tiff, arr, compress=compress)
        arr_tiff.seek(0)
        with io.fopen(path, 'wb') as tiff_file:
            tiff_file.write(arr_tiff.read())
    else:
        tifffile.imsave(path, arr, compress=compress)
