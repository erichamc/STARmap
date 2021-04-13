"""Routines for reading HDF5 files with optional preprocessing."""
import logging
import operator
import tempfile

import h5py
import numpy as np
from aiohttp import ClientPayloadError
from gcsfs.utils import HttpError
from skimage import transform

from starmap import io

logger = logging.getLogger(__name__)


def read_hdf5(
    filename, group, shape=None, zoom_xy=None, pixel_rescale_xy=None, pixel_step_z=None
):
    """Read HDF file, applying optional zoom in the x-y direction, pixels rescaling, and z-slice stepping.

    Parameters
    ----------
    filename: str
        file containing data in keys listed in groups
    group: str
        list of keys containing data (each key is one channel)
    shape: tuple of int
        Shape of the data to extract; can be smaller than the actual data shape, if desired.
    zoom_xy: optional float
        Rescaling (>1) in the radial plane to apply to data.  Used to correct for chromatic aberrations.
    pixel_rescale_xy: optional float
        Rescaling (>1) of the pixel sizes to degrade resolution for studying effects of lower resolution.
    pixel_step_z: optional int
        Stepping (>1) in the z-direction to drop slices for studying effects of lower resolution.
    """
    try:
        arr = get_array(filename, group, shape, pixel_step_z)
    except (AttributeError, HttpError, ClientPayloadError) as err:
        if not io.is_gcs(filename):
            raise  # Reraise for non-gcs files, as it is a different error

        # GCS files cannot be seek-ed.  On occassion, the microscrope writes out a file in such a way that
        # it needs a seek, which throws an AttributeError if reading a GCS file.  In this case, we return zeros.
        # This seems to happen in 1 in ~2000 files.
        logger.debug(
            "Error accessing HDF5 group within GCS file.  Falling back to gsutil:\nfile: %s\ngroup: %s\nerror:%s",
            filename,
            group,
            err,
        )
        with tempfile.TemporaryDirectory(
            dir="/workdir"
        ) as dirname:  # TODO: parameterize
            local_filename = io.join(dirname, "local.hdf5")
            io.copy(filename, local_filename)
            arr = get_array(local_filename, group, shape, pixel_step_z)

    img = zoom_xy_and_crop(arr, zoom_xy)
    return coarsen(img, pixel_rescale_xy)


def get_array(filename, group, shape, pixel_step_z):
    h5f = h5py.File(io.fopen(filename, "rb"), "r")
    arr = h5f.get(group)
    if shape:
        arr = arr[: shape[0] : pixel_step_z, : shape[1], : shape[2]]
    else:
        arr = arr[::pixel_step_z]
    return arr


def coarsen(img, pixel_rescale_xy):
    if pixel_rescale_xy is None:
        return img
    round_div = lambda num, den: int(round(num / den))
    shape = (
        img.shape[0],
        round_div(img.shape[1], pixel_rescale_xy),
        round_div(img.shape[2], pixel_rescale_xy),
    )
    return transform.resize(img, shape)


# TODO: Move this function out of I/O code.
def zoom_xy_and_crop(img, zoom_xy, max_img_slice_bytes=6e8):
    """Zoom image in xy dimension and center-crop back to original size.

    Occurs on the GPU, so care must be taken about memory allocation.
    A max_img_slice_bytes of ~600MB keeps GPU usage below ~8GB.

    Parameters
    ----------
    img : ndarray
        3d image to be zoomed in the xy planes.
    zoom_xy : float
        Zoom scale.  Must be >1
    max_img_slice_bytes : int
        Images larger than this will be sliced and GPU computations done on each slice.

    Returns
    -------
    img_zoom : ndarray
        Image with the same dimension as img.
    """
    if zoom_xy is None or zoom_xy == 1:
        return img

    assert img.ndim == 3
    assert zoom_xy > 1

    img_mem = img.size * img.itemsize
    if img_mem <= max_img_slice_bytes:
        return _zoom_xy_and_crop(img, zoom_xy)

    # Too big for GPU, slice along z-dimension.
    num_slices = int(np.ceil(img_mem / max_img_slice_bytes))
    step = int(np.ceil(img.shape[0] / num_slices))

    slices = []
    for start in range(0, img.shape[0], step):
        slice_scaled = _zoom_xy_and_crop(img[start : start + step], zoom_xy)
        slices.append(slice_scaled)
    return np.concatenate(slices)


def _zoom_xy_and_crop(img, zoom_xy):
    assert img.ndim == 3
    assert zoom_xy > 1

    import cupy as cp
    from cupyimg.scipy import ndimage

    img_cp = cp.asarray(img)
    scale = (1, zoom_xy, zoom_xy)

    # For order>1, boundary conditions only implemented correctly for
    # 'mirror', 'wrap' and 'reflect'.
    # https://github.com/mritools/cupyimg/blob/dd6f8fa6ef394ddf93d2c02ca320e7f99fb0c57a/cupyimg/scipy/ndimage/interpolation.py#L849
    img_resize = ndimage.zoom(img_cp, scale, order=3, mode="mirror")

    # Crop out center of image to make it the same size.
    start = tuple(map(lambda a, da: (a - da) // 2, img_resize.shape, img.shape))
    end = tuple(map(operator.add, start, img.shape))
    slices = tuple(map(slice, start, end))

    return cp.asnumpy(img_resize[slices])
