"""Library for doing cuda-based deconvolution of cupy arrarys."""

import cupy as cp
from cupyx.scipy import fft
import dask
import numpy as np

from starmap import io
from starmap import io_lib
from starmap import terastitcher_xml


def deconvolve_tiff_stack(in_path, channels, data_psf, out_path, deconvolve_iters):
    """Copies over updated terastitcher XML files and returns dasks tasks to deconvolve a tiff stack."""
    tasks = []
    for channel_dir in io.listdir(in_path):

        channel = int(channel_dir[3:])  # e.g., CH_1

        in_subdir = io.join(in_path, channel_dir)
        out_subdir = io.join(out_path, channel_dir)
        io.makedirs(out_subdir, exist_ok=True)

        for filename in io.listdir(in_subdir):
            in_file = io.join(in_subdir, filename)
            out_file = io.join(out_subdir, filename)

            if in_file.endswith('.xml'):
                xml_data = io.fopen(in_file, 'r').read()
                xml_data = terastitcher_xml.update_dir(xml_data, out_subdir)
                io.fopen(out_file, 'w').write(xml_data)
            else:
                if channel in channels:
                    # TODO: be careful that data_psf does not become too large here.
                    task = dask.delayed(deconvolve_tiff_file)(in_file, out_file, data_psf.sel(channel=channel),
                                                              deconvolve_iters)
                else:
                    task = dask.delayed(io.copy)(in_file, out_file)
                tasks.append(task)

    return tasks


def deconvolve_tiff_file(in_file, out_file, data_psf, deconvolve_iters):
    tiff_data = io_lib.read_tiff(in_file)

    tiff_data = cp.asarray(tiff_data, dtype=np.float)
    data_psf = cp.asarray(data_psf, dtype=np.float)

    deconv_data = deconvolve(tiff_data, data_psf, deconvolve_iters)

    deconv_data = cp.asnumpy(deconv_data)
    deconv_data = deconv_data.astype(np.uint16)

    io_lib.write_tiff(out_file, deconv_data, compress=1)


def deconvolve(data, psf, iters, epsilon=1e-6, clip_negative=True, start_constant=True):
    psf /= psf.sum()

    target_shape = pad_pow2(data.shape)
    data_padded = pad_around_center(data, target_shape, mode='reflect')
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
            decon = cp.maximum(decon, 0.)

    return unpad_around_center(decon, data.shape)


def conv(data, kernel_fft):
    return cp.real(fft.ifftn(fft.fftn(data.astype(cp.complex64)) * kernel_fft))


def pad_pow2(shape):
    shape = np.array(shape, dtype=np.float)
    bases = np.ceil(np.log2(shape)).astype(np.int)
    return tuple(2**bases)


def pad_around_center(arr, target_shape, mode='constant'):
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
