"""Library for doing cuda-based deconvolution of cupy arrarys."""
import numpy as np


# Some aspects of the following were taken from:
# https://blog.dask.org/2020/11/12/deconvolution
def deconvolve(img, psf, iters, epsilon=1e-6, clip_negative=True, start_constant=True):
    from cupyx.scipy import fft

    psf /= psf.sum()

    # Pad PSF with zeros to match image shape
    pad_r, pad_l = np.divmod(np.array(img.shape) - np.array(psf.shape), 2)
    pad_l += pad_r
    psf = np.pad(psf, tuple(zip(pad_l, pad_r)), "constant", constant_values=0)

    # Recenter PSF at the origin
    # Needed to ensure PSF doesn't introduce an offset when
    # convolving with image
    for i in range(psf.ndim):
        psf = np.roll(psf, psf.shape[i] // 2, axis=i)

    psf = fft.fftn(psf)
    psf_conj = psf.conj()

    if start_constant:
        decon = np.full_like(img, 0.5)
    else:
        decon = np.copy(img)

    def convolve(data, kernel_fft):
        return np.real(fft.ifftn(fft.fftn(data) * kernel_fft))

    for _ in range(iters):
        conv1 = convolve(decon, psf)
        blur1 = img / conv1
        if epsilon:
            blur1[conv1 < epsilon] = 0
        conv2 = convolve(blur1, psf_conj)
        decon *= conv2
        if clip_negative:
            decon[decon < 0] = 0

    return decon
