"""Routines for reading HDF5 files with optional preprocessing."""
import logging
import operator
import tempfile

import h5py
from scipy import ndimage

from starmap import io

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def read_hdf5(filename, group, shape=None, scale_xy=None):
    """Read HDF file, optinoally scaling in the xy direction.

    Parameters
    ----------
    filename: str
        file containing data in keys listed in groups
    group: str
        list of keys containing data (each key is one channel)
    shape: tuple of int
        Shape of the data to extract; can be smaller than the actual data shape, if desired.
    scale_xy: optional float
        Rescaling (>1) in the radial plane to apply to data.  Used to correct for chromatic aberrations.
    """
    try:
        arr = get_array(filename, group, shape)
    except AttributeError as err:
        if not io.is_gcs(filename):
            raise  # Reraise for non-gcs files, as it is a different error

        # GCS files cannot be seek-ed.  On occassion, the microscrope writes out a file in such a way that
        # it needs a seek, which throws an AttributeError if reading a GCS file.  In this case, we return zeros.
        # This seems to happen in 1 in ~2000 files.
        logger.warning('Error accessing HDF5 group within GCS file:\nfile: %s\ngroup: %s\nerror:%s', filename, group,
                       err)
        with tempfile.TemporaryDirectory(dir='/workdir') as dirname:  # TODO: parameterize
            local_filename = io.join(dirname, 'local.hdf5')
            io.copy(filename, local_filename)
            arr = get_array(local_filename, group, shape)

    if scale_xy and scale_xy != 1:
        scale = (1, scale_xy, scale_xy)
        arr = rescale_and_recrop(arr, scale)
    return arr


def get_array(filename, group, shape):
    logger.warning('Getting array from hdf5 file %s', filename)
    h5f = h5py.File(io.fopen(filename, 'rb'), 'r')
    arr = h5f.get(group)
    if shape:
        arr = arr[:shape[0], :shape[1], :shape[2]]
    else:
        arr = arr[()]
    return arr


# TODO: Move this function out of I/O code.
def rescale_and_recrop(img, scale):
    if any(s < 1 for s in scale):
        raise ValueError('All scales need to be greater than 1: %s' % str(scale))
    img_resize = ndimage.zoom(img, scale, order=3, mode='nearest')
    start = tuple(map(lambda a, da: (a - da) // 2, img_resize.shape, img.shape))
    end = tuple(map(operator.add, start, img.shape))
    slices = tuple(map(slice, start, end))
    return img_resize[slices]
