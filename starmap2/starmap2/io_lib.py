from io import BytesIO

import h5py
import imageio
from skimage.external import tifffile

from starmap2 import io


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
    return arr[:shape[0], :shape[1], :shape[2]]
