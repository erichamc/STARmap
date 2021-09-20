"""Reading and writing data files."""
import json
import logging
import tempfile

import imageio
import tifffile

from starmap.utils import os_lib

logger = logging.getLogger(__name__)


def write_text(path, data):
    with os_lib.fopen(path, "w") as outfile:
        outfile.write(data)


def read_json(path):
    """Read in a file containing a JSON object."""
    return json.load(os_lib.fopen(path, "r"))


def write_json(path, data):
    data = json.dumps(data, indent=4, sort_keys=True)
    with os_lib.fopen(path, "w") as json_file:
        json_file.write(data)


def write_binary(path, data):
    with os_lib.fopen(path, "wb") as binary_file:
        binary_file.write(data)


def read_tiff(path):
    if os_lib.is_gcs(path):
        try:
            img_bytes = os_lib.gcs().cat(path)
        except FileNotFoundError as error:  # Original error does not give filename, so rewrite it.
            raise FileNotFoundError("Could not open %s" % path) from error
        return imageio.core.asarray(imageio.volread(img_bytes, "TIFF"))
    return tifffile.imread(path)


def write_tiff(path, arr, **kwargs):
    os_lib.makedirs(os_lib.dirname(path), exist_ok=True)
    if os_lib.is_gcs(path):
        # # Writing a tiff involves seeking around, which GCS files cannot do.
        # # First dump to in-memory object, then stream that to the GCS file.
        # arr_tiff = BytesIO()
        # tifffile.imsave(arr_tiff, arr, **kwargs)
        # arr_tiff.seek(0)
        # with io.fopen(path, 'wb') as tiff_file:
        #     tiff_file.write(arr_tiff.read())
        with tempfile.TemporaryDirectory(dir="/workdir") as tmpdir:
            local_tiff_fname = os_lib.join(tmpdir, "local.tiff")
            tifffile.imsave(local_tiff_fname, arr, **kwargs)
            os_lib.copy(local_tiff_fname, path)
    else:
        tifffile.imsave(path, arr, **kwargs)
