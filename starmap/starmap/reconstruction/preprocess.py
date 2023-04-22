"""Library for doing background removal and deconvolution on parallel chunks."""
import logging

import dask.array as da
import numpy as np

from . import deconvolution, filters

logger = logging.getLogger(__name__)


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""

# Found deconv uses 12GB on GPU when:
# - ~300 z-slices
# - xy chunks for 256
# - PSF 32x96x96
# - multiplier of 1.3 **
# - dtype was float64 **
# This is about the largest we want, so keep the block size below near 256^3.
# TODO: Revisit this default.  Now using a fixed multiplier of 0.5 and dtype of float32
def preprocess_image(
    image,
    bg_subtract,
    tophat_selem,
    tophat_filter_sigma,
    deconv_psf,
    deconv_iters,
    footprint,
    sigmas,
    mincut,
    block_size_voxels=2 ** 24,
):
    """Apply background filtering and run deconvolution on a dask.array.
    Alternatively apply white-tophat filtering and mincut.

    Parameters
    ----------
    image : 3d np.array
        Data to filter and deconvolve.
    bg_subtract: float
        Number to subtract from the image.  Used for camera noise.
    tophat_selem : 3d np.array
        Structuring element of the top-hat transform used in background estimation.
    tophat_filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate with top-hat transform.
    deconv_psf : 3d np.array
        PSF for deconvolutions
    deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.
    footprint : int
        Pixel size of footprint for white-tophat structuring element
    sigmas : tuple
        Low, high sigma for Difference of Gaussians filter
    mincut : float
        Number to subtract from the image to remove background post filtering.

    Returns
    -------
    data_preprocessed: dask.Array shaped like `data`
    """
    image = da.asarray(image).astype(np.float32)

    # Take a fastpath if no GPU work is needed.
    if bg_subtract is not None and deconv_psf is None and tophat_selem is None and tophat_filter_sigma is None and footprint is None:
        return image

    if bg_subtract is not None:
        image = da.clip(image - bg_subtract, 0, None)

    if deconv_psf is not None:
        assert image.ndim == deconv_psf.ndim
        deconv_psf = deconv_psf.astype(np.float32)
        depth = np.array(deconv_psf.shape) // 2
    else:
        depth = np.zeros(image.ndim)

    if tophat_selem is not None:
        depth = np.maximum(depth, tophat_selem.shape)

    if tophat_filter_sigma is not None:
        depth = np.maximum(depth, tophat_filter_sigma)

    depth = tuple(np.ceil(depth).astype(np.int64))
    logger.info("preprocessing depth is set to %s", depth)

    block_size_limit = block_size_voxels * image.itemsize
    image = image.rechunk("auto", block_size_limit=block_size_limit)
    logger.info("chunks set to %s", image.chunks)

    import cupy as cp
    if not cp.cuda.is_available():
        process_fn = preprocess_chunk_cpu
    else:
        process_fn = preprocess_chunk

    return da.map_overlap(
        process_fn,
        image,
        depth=depth,
        boundary="reflect",
        dtype=np.float32,
        tophat_selem=tophat_selem,
        tophat_filter_sigma=tophat_filter_sigma,
        psf=deconv_psf,
        deconv_iters=deconv_iters,
        footprint=footprint,
        sigmas=sigmas,
        mincut=mincut
    )


def preprocess_chunk(
    chunk, tophat_selem, tophat_filter_sigma, psf, deconv_iters, footprint, sigmas, mincut, block_info=None
):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk)

    if tophat_selem is not None:
        chunk_cp = filters.dots(chunk_cp, tophat_selem, tophat_filter_sigma)

    if psf is not None:
        psf_cp = cp.asarray(psf)
        chunk_cp = deconvolution.deconvolve(chunk_cp, psf_cp, deconv_iters)

    if footprint is not None:
        chunk_cp = filters.white_tophat(chunk_cp, footprint, mincut)
        
    if sigmas is not None:
        chunk_cp = filters.dog(chunk_cp, sigmas[0], sigmas[1], mincut)

    chunk = cp.asnumpy(chunk_cp)
    del chunk_cp
    return chunk

def preprocess_chunk_cpu(
    chunk, tophat_selem, tophat_filter_sigma, psf, deconv_iters, footprint, sigmas, mincut, block_info=None
):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
        
    if sigmas is not None:
        chunk = filters.dog_cpu(chunk, sigmas[0], sigmas[1], mincut)

    return chunk

                       
def apply_affine(img, transformation, max_img_slice_bytes=6e8):
    
    img = np.squeeze(img)

    img_mem = img.size * img.itemsize

    import cupy as cp
    if not cp.cuda.is_available():
        affine_fn = _apply_affine_cpu
    else:
        affine_fn = _apply_affine

    if img_mem <= max_img_slice_bytes:
        return affine_fn(img, transformation)

    # Too big for GPU, slice along z-dimension.
    num_slices = int(np.ceil(img_mem / max_img_slice_bytes))
    step = int(np.ceil(img.shape[0] / num_slices))

    result = np.empty_like(img)
    for start in range(0, img.shape[0], step):
        result[start : start + step] = affine_fn(
            img[start : start + step], transformation
        )
    return result

def _apply_affine(img, transformation):
    """ Apply a rotation, rescaling, and translation (in 2D) to a 3D image stack.
    Transform is a tuple of 2D (XY) (rotation, scale) and 3D translation, defined from reference->im.
    Applying the transformation is rotate(-rotation), rescale(1/rescale), shift(translation)
    """
    import cupy as cp
    from cupyx.scipy import ndimage

    orig_shape = img.shape
    angle, scale, translation = transformation
    
    doRotate = not (np.abs(angle)<1e-6)
    doScale = not ((scale-1)<1e-6)
    #doShift = not (np.all(np.abs(translation)<1e-6))
    
    # if no transform to be done, pass through
    if (not doRotate) and (not doScale):# and (not doShift):
        return img
    
    angle = cp.array(-angle)
    scale = cp.array([1.00, float(1/scale), float(1/scale)])
    translation = cp.hstack([0.0, cp.array(translation)])
    
    im = cp.asarray(img)
    if doRotate:
        im = ndimage.rotate(im, angle, axes=(1,2), reshape=False)
    if doScale:
        im = ndimage.zoom(im, scale)
    
    # pad/crop result to same shape as original im (only in xy)
    yfill = (orig_shape[1]-im.shape[1])/2
    xfill = (orig_shape[2]-im.shape[2])/2
    pad_array = [0,
                 [np.max([0,np.floor(yfill).astype('int')]),np.max([0,np.ceil(yfill).astype('int')])],
                 [np.max([0,np.floor(xfill).astype('int')]),np.max([0,np.ceil(xfill).astype('int')])]]
    if (yfill>0) or (xfill>0):
        im = cp.pad(im, pad_array)
    if (yfill<0):
        im = im[:, np.floor(np.abs(yfill)).astype('int'):-np.ceil(np.abs(yfill)).astype('int'), :][:,:orig_shape[1],:]
    if (xfill<0):
        im = im[:, :, np.floor(np.abs(xfill)).astype('int'):-np.ceil(np.abs(xfill)).astype('int')][:,:,:orig_shape[2]]
    img = cp.asnumpy(im)
    del im
    return img

def _apply_affine_cpu(img, transformation):
    """ Apply a rotation, rescaling, and translation (in 2D) to a 3D image stack.
    Transform is a tuple of 2D (XY) (rotation, scale) and 3D translation, defined from reference->im.
    Applying the transformation is rotate(-rotation), rescale(1/rescale), shift(translation)
    """
    from scipy import ndimage

    orig_shape = img.shape
    angle, scale, translation = transformation
    
    doRotate = not (np.abs(angle)<1e-6)
    doScale = not ((scale-1)<1e-6)
    #doShift = not (np.all(np.abs(translation)<1e-6))
    
    # if no transform to be done, pass through
    if (not doRotate) and (not doScale):# and (not doShift):
        return img
    
    angle = np.array(-angle)
    scale = np.array([1.00, float(1/scale), float(1/scale)])
    translation = np.hstack([0.0, cp.array(translation)])
    
    im = img
    if doRotate:
        im = ndimage.rotate(im, angle, axes=(1,2), reshape=False)
    if doScale:
        im = ndimage.zoom(im, scale)
    
    # pad/crop result to same shape as original im (only in xy)
    yfill = (orig_shape[1]-im.shape[1])/2
    xfill = (orig_shape[2]-im.shape[2])/2
    pad_array = [0,
                 [np.max([0,np.floor(yfill).astype('int')]),np.max([0,np.ceil(yfill).astype('int')])],
                 [np.max([0,np.floor(xfill).astype('int')]),np.max([0,np.ceil(xfill).astype('int')])]]
    if (yfill>0) or (xfill>0):
        im = np.pad(im, pad_array)
    if (yfill<0):
        im = im[:, np.floor(np.abs(yfill)).astype('int'):-np.ceil(np.abs(yfill)).astype('int'), :][:,:orig_shape[1],:]
    if (xfill<0):
        im = im[:, :, np.floor(np.abs(xfill)).astype('int'):-np.ceil(np.abs(xfill)).astype('int')][:,:,:orig_shape[2]]
    img = im
    return img

def apply_transforms(img, affine, shift, max_img_slice_bytes=6e8):
    
    import cupy as cp
    if not cp.cuda.is_available():
        from scipy import ndimage
    else:
        from cupyx.scipy import ndimage
    from starmap import registration
    from starmap.utils import utils_lib

    img_mem = img.size * img.itemsize
    # If we can fit the whole thing onto the GPU, just go for it
    if img_mem <= max_img_slice_bytes:
        if not cp.cuda.is_available():
            img = img.astype(np.float32)
            img = _apply_affine_cpu(img, affine)
            img = ndimage.shift(img, shift, output=img)
        else:
            img = cp.array(img.astype(np.float32))
            img = _apply_affine(img, affine)
            img = ndimage.shift(img, cp.array(shift), output=img)
        

    # Otherwise, subdivide along z -- first with Dask, then by chunking on CPU
    else:
        img = img.astype(np.float32)
        img = apply_affine(img, affine, max_img_slice_bytes=max_img_slice_bytes)
        num_slices = int(np.ceil(img_mem / max_img_slice_bytes))
        # chunk along z
        step = int(np.ceil(img.shape[0]/num_slices))
        img = da.from_array(np.expand_dims(img,0), chunks=[1, step, img.shape[1]//2, img.shape[2]//2])
        depth = np.ceil(np.abs(shift)).copy().astype(np.int32)
        #depth[1:] = 0
        # use dask to chunk shift operation in z while using data from borders 
        affine_translate = np.hstack([0.0, affine[2]])
        shifts = np.expand_dims(shift+affine_translate, (0, 1, 2, 3)).astype(np.float32)
        shifts = da.from_array(np.tile(shifts, (1, num_slices, 2, 2, 1))).rechunk({1: 1, 2: 1, 3: 1})
        img = registration.apply_shifts(img, shifts, depth)
        (img,) = utils_lib.compute(img, scheduler='synchronous')
        img = np.squeeze(img)
    return img


                    