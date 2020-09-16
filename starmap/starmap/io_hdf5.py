"""Routines for reading HDF5 files with optional preprocessing."""
import logging
import operator

import h5py
import numpy as np
from scipy import ndimage

from starmap import io

logger = logging.getLogger(__name__)


def read_hdf5(filename, groups, shape, scales_xy=None):
    """Read HDF file, optinoally scaling in the xy direction.

    Parameters
    ----------
    filename: str
        file containing data in keys listed in groups
    groups: list of str
        list of keys containing data (each key is one channel)
    shape: tuple of int
        Shape of the data to extract; can be smaller than the actual data shape, if desired.
    scales_xy: optional list of floats, with length equal to length of groups
        Rescaling (>1) to apply to each channel.  Used to correct for chromatic aberrations.
    """
    if scales_xy and len(scales_xy) != len(groups):
        raise ValueError('XY Scales (%d) and channel groups (%d) do not have same length' % (scales_xy, groups))
    h5f = h5py.File(io.fopen(filename, 'rb'), 'r')
    arrs = [h5f.get(group) for group in groups]
    try:
        if scales_xy:
            return np.stack([shape_and_scale(arr, shape, scale_xy) for arr, scale_xy in zip(arrs, scales_xy)])
        return np.stack([shape_and_scale(arr, shape) for arr in arrs])
    except AttributeError as err:
        if io.is_gcs(filename):
            # GCS files cannot be seek-ed.  On occassion, the microscrope writes out a file in such a way that
            # it needs a seek, which throws an AttributeError if reading a GCS file.  In this case, we return zeros.
            # This seems to happen in 1 in ~2000 files.
            logger.warning('Error accessing HDF5 group within GCS file:\nfile: %s\ngroups: %s\nerror:%s', filename,
                           groups, err)
            return np.zeros(shape, dtype=arrs[0].dtype)
        raise  # Reraise for non-gcs files, as it is a different error


def shape_and_scale(arr, shape, scale_xy=None):
    arr = arr[:shape[0], :shape[1], :shape[2]]
    if scale_xy and scale_xy != 1:
        scale = (1, scale_xy, scale_xy)
        arr = rescale_and_recrop(arr, scale)
    return arr


def rescale_and_recrop(img, scale):
    if any(s < 1 for s in scale):
        raise ValueError('All scales need to be greater than 1: %s' % str(scale))
    img_resize = ndimage.zoom(img, scale, order=3, mode='nearest')
    start = tuple(map(lambda a, da: (a - da) // 2, img_resize.shape, img.shape))
    end = tuple(map(operator.add, start, img.shape))
    slices = tuple(map(slice, start, end))
    return img_resize[slices]
