import operator

import numpy as np
from skimage import transform


def rescale_image(data, zoom_xy, pixel_rescale_xy, pixel_step_z):
    data = data.astype(np.float32)
    if pixel_step_z is not None:
        data = data[::pixel_step_z]
    if zoom_xy is not None:
        data = zoom_xy_and_crop(data, zoom_xy)
    if pixel_rescale_xy is not None:
        data = coarsen(data, pixel_rescale_xy)
    return data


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
        Image of dtype np.float32 with the same dimension as img.
    """
    if abs(zoom_xy - 1) < 1e-5:
        return img
    assert img.ndim == 3
    assert zoom_xy > 1

    img_mem = img.size * img.itemsize
    if img_mem <= max_img_slice_bytes:
        return _zoom_xy_and_crop(img, zoom_xy)

    # Too big for GPU, slice along z-dimension.
    num_slices = int(np.ceil(img_mem / max_img_slice_bytes))
    step = int(np.ceil(img.shape[0] / num_slices))

    result = np.empty_like(img)
    for start in range(0, img.shape[0], step):
        result[start : start + step] = _zoom_xy_and_crop(
            img[start : start + step], zoom_xy
        )
    return result


def _zoom_xy_and_crop(img, zoom_xy):
    import cupy as cp
    from cupyx.scipy import ndimage

    img_cp = cp.asarray(img)
    scale = (1, zoom_xy, zoom_xy)

    img_resize = ndimage.zoom(img_cp, scale)

    # Crop out center of image to make it the same size.
    start = tuple(map(lambda a, da: (a - da) // 2, img_resize.shape, img.shape))
    end = tuple(map(operator.add, start, img.shape))
    slices = tuple(map(slice, start, end))

    return cp.asnumpy(img_resize[slices])


def coarsen(image, pixel_rescale_xy):
    assert image.ndim == 3
    assert pixel_rescale_xy > 1

    if isinstance(pixel_rescale_xy, (int, np.integer)):
        factors = (1, pixel_rescale_xy, pixel_rescale_xy)
        return transform.downscale_local_mean(image, factors)

    round_div = lambda num, den: int(round(num / den))
    shape = (
        image.shape[0],
        round_div(image.shape[1], pixel_rescale_xy),
        round_div(image.shape[2], pixel_rescale_xy),
    )
    return transform.resize(
        image, shape, order=3, preserve_range=True, anti_aliasing=True
    )

def downscale_xy(image, factor):
    assert image.ndim == 4
    final_xy_sizes = (np.array(image.shape[-2:]) / factor).astype("int")
    trim_xy_sizes = ((np.array(image.shape[-2:]) / factor).astype('int')*factor).astype("int")
    image_trim = image[:,:,:trim_xy_sizes[0], :trim_xy_sizes[1]]
    shapes = (image_trim.shape[0], image_trim.shape[1], final_xy_sizes[0], factor, final_xy_sizes[1], factor) 
    return image_trim.reshape(shapes).mean(-1).mean(-2)