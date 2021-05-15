"""Library for doing cuda-based deconvolution of cupy arrarys."""
# pylint: disable=import-outside-toplevel
import numpy as np


def deconvolve(data, psf, iters, epsilon=1e-6, clip_negative=True, start_constant=True):
    import cupy as cp
    from cupyx.scipy import fft

    psf = psf / psf.sum()

    target_shape = pad_pow2(data.shape)
    data_padded = pad_around_center(data, target_shape, mode="reflect")
    kern_padded = pad_around_center(psf, target_shape)
    kern_padded = fft.ifftshift(kern_padded).astype(cp.complex64)

    kern_fft = fft.fftn(kern_padded)
    kern_fft_conj = cp.conj(kern_fft)

    if start_constant:
        decon = cp.full(data_padded.shape, 0.5)  # 0.5 seems arbitrary?
    else:
        decon = data_padded

    for _ in range(iters):
        conv1 = conv(decon, kern_fft)
        blur1 = data_padded / conv1
        if epsilon:
            blur1 = cp.where(conv1 < epsilon, cp.zeros_like(data_padded), blur1)
        conv2 = conv(blur1, kern_fft_conj)
        decon *= conv2
        if clip_negative:
            decon = cp.maximum(decon, 0.0)

    return unpad_around_center(decon, data.shape)


def conv(data, kernel_fft):
    import cupy as cp
    from cupyx.scipy import fft

    return cp.real(fft.ifftn(fft.fftn(data.astype(cp.complex64)) * kernel_fft))


def pad_pow2(shape):
    shape = np.array(shape, dtype=np.float64)
    bases = np.ceil(np.log2(shape)).astype(np.int64)
    return tuple(2 ** bases)


def pad_around_center(arr, target_shape, mode="constant"):
    import cupy as cp

    arr_shape = np.asarray(arr.shape)
    target_shape = np.asarray(target_shape)

    lopad = (target_shape - arr_shape + 1) // 2
    hipad = target_shape - arr_shape - lopad
    padding = np.stack([lopad, hipad], axis=1)
    return cp.pad(arr, padding, mode=mode)


def unpad_around_center(arr, source_shape):
    begin = (np.array(arr.shape) - np.asarray(source_shape) + 1) // 2
    slices = tuple(slice(b, b + s) for b, s in zip(begin, source_shape))
    return arr[slices]
