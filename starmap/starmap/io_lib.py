"""Reading and writing data files."""

from io import BytesIO
import json
import logging

import h5py
import imageio
import numpy as np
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


def write_tiff(path, arr):
    io.makedirs(io.dirname(path), exist_ok=True)
    if io.is_gcs(path):
        # Writing a tiff involves seeking around, which GCS files cannot do.
        # First dump to in-memory object, then stream that to the GCS file.
        arr_tiff = BytesIO()
        tifffile.imsave(arr_tiff, arr, compress=5)
        arr_tiff.seek(0)
        with io.fopen(path, 'wb') as tiff_file:
            tiff_file.write(arr_tiff.read())
    else:
        tifffile.imsave(path, arr, compress=5)


def read_hdf5(fname, group, shape):
    h5f = h5py.File(io.fopen(fname, 'rb'), 'r')
    arr = h5f.get(group)
    try:
        return arr[:shape[0], :shape[1], :shape[2]]
    except AttributeError as err:
        if io.is_gcs(fname):
            # GCS files cannot be seek-ed.  On occassion, the microscrope writes out a file in such a way that
            # it needs a seek, which throws an AttributeError if reading a GCS file.  In this case, we return zeros.
            # This seems to happen in 1 in ~2000 files.
            logger.warning('Error accessing HDF5 group within GCS file:\nfile: %s\ngroup: %s\nerror:%s', fname, group,
                           err)
            return np.zeros(shape, dtype=arr.dtype)
        raise  # Reraise for non-gcs files, as it is a different error
