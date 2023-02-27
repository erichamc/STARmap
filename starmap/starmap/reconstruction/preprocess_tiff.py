import dask
import numpy as np

from starmap.storage import terastitcher_xml
from starmap.utils import io_lib, os_lib, utils_lib

from . import preprocess, rescaling


def preprocess_tiff_stack(
    in_path,
    channels,
    out_path,
    zoom_xy,
    pixel_rescale_xy,
    pixel_step_z,
    bg_subtract,
    tophat_selem,
    tophat_filter_sigma,
    psf_data,
    deconv_iters,
    footprint,
    mincut
):
    """Copies over updated terastitcher XML files and returns dasks tasks to preprocess a tiff stack."""

    if zoom_xy is None:
        zoom_xy = {}

    tasks = []
    for channel_dir in os_lib.listdir(in_path):

        channel = int(channel_dir[3:])  # e.g., CH_1

        in_subdir = os_lib.join(in_path, channel_dir)
        out_subdir = os_lib.join(out_path, channel_dir)
        os_lib.makedirs(out_subdir, exist_ok=True)

        for filename in os_lib.listdir(in_subdir):
            in_file = os_lib.join(in_subdir, filename)
            out_file = os_lib.join(out_subdir, filename)

            if in_file.endswith(".xml"):
                xml_data = os_lib.fopen(in_file, "r").read()
                xml_data = terastitcher_xml.update_dir(xml_data, out_subdir)
                os_lib.fopen(out_file, "w").write(xml_data)
            else:
                if channel in channels:
                    psf = None
                    if psf_data is not None:
                        psf = psf_data[channel]
                    task = dask.delayed(preprocess_tiff)(
                        in_file,
                        out_file,
                        zoom_xy.get(channel),
                        pixel_rescale_xy,
                        pixel_step_z,
                        bg_subtract,
                        tophat_selem,
                        tophat_filter_sigma,
                        psf,
                        deconv_iters,
                        footprint,
                        mincut
                    )
                else:
                    task = dask.delayed(os_lib.copy)(in_file, out_file)
                tasks.append(task)

    return tasks


def preprocess_tiff(
    in_file,
    out_file,
    zoom_xy,
    pixel_rescale_xy,
    pixel_step_z,
    bg_subtract,
    tophat_selem,
    tophat_filter_sigma,
    deconv_psf,
    deconv_iters,
    footprint,
    mincut
):
    data = io_lib.read_tiff(in_file)
    orig_type = data.dtype
    data = rescaling.rescale_image(
        data,
        zoom_xy=zoom_xy,
        pixel_rescale_xy=pixel_rescale_xy,
        pixel_step_z=pixel_step_z,
    )

    data = preprocess.preprocess_image(
        data,
        bg_subtract=bg_subtract,
        tophat_selem=tophat_selem,
        tophat_filter_sigma=tophat_filter_sigma,
        deconv_psf=deconv_psf,
        deconv_iters=deconv_iters,
        footprint=footprint,
        mincut=mincut
    )

    # Cannot have multiple threads accessing GPU on the worker, so process each chunk sequentially
    # using 'synchronous'
    data = data.astype(orig_type)
    (data,) = utils_lib.compute(data, scheduler="synchronous")
    io_lib.write_tiff(out_file, data)


def align_and_filter(
    fovs,
    fov_len,
    resolution_nm,
    round_n,
    tiff_path,
    processed_path,
    fov_round_shifts,
    channel_affine_transforms,
    shift_channels,
    filter_channels):
    """ Returns dask delayed tasks over FOVs for aligning, filtering, and writing data.
    """
    
    tasks = []

    for channel_dir in os_lib.listdir(tiff_path):

        channel = int(channel_dir[3:])  # e.g., CH_1

        in_subdir = os_lib.join(tiff_path, channel_dir)
        out_subdir = os_lib.join(processed_path, channel_dir)
        os_lib.makedirs(out_subdir, exist_ok=True)

        if (channel in shift_channels) or (channel in filter_channels):
            try:
                channel_affine = channel_affine_transforms[channel]
            except:
                channel_affine = [0., 1., np.zeros(2)]

            for fov in fovs:
                fov_inpath = os_lib.join(in_subdir, f"F{fov.zfill(fov_len)}.tif")
                fov_outpath = os_lib.join(out_subdir, f"F{fov.zfill(fov_len)}.tif")
                tasks.append(
                    dask.delayed(_align_and_filter)(
                        fov_inpath,
                        fov_outpath,
                        resolution_nm,
                        round_n,
                        fov_round_shifts[fov][round_n], # check this
                        channel_affine,
                        channel in shift_channels, # do_shift
                        channel in filter_channels # do_filter
                    )
                )
    
    return tasks

def _align_and_filter(
    fov_inpath,
    fov_outpath,
    resolution_nm,
    round_n,
    fov_shift,
    channel_affine,
    do_shift, # do_shift
    do_filter # do_filter
):
    """ Aligns, filters a given round-channel-fov stack, and writes the data.
    """
    import cupy as cp
    if do_shift or do_filter:
        img = io_lib.read_tiff(fov_inpath)
        orig_type = img.dtype
        if do_filter:
            sigma_low = np.array([200.,100.,100.])/resolution_nm
            sigma_high = 3*sigma_low
            img = preprocess.preprocess_image(
                        img,
                        bg_subtract=None,
                        tophat_selem=None,
                        tophat_filter_sigma=None,
                        deconv_psf=None,
                        deconv_iters=None,
                        footprint=None,
                        sigmas=(sigma_low, sigma_high),
                        mincut=2,
                        block_size_voxels=2 ** 24,
            )
            img = img.astype(orig_type)
            (img,) = utils_lib.compute(img, scheduler="synchronous")
            mempool = cupy.get_default_memory_pool()
            pinned_mempool = cupy.get_default_pinned_memory_pool()
            mempool.free_all_blocks()
            pinned_mempool.free_all_blocks()
        if do_shift:
            img = preprocess.apply_transforms(img, channel_affine, fov_shift)
            img = img.astype(orig_type)
        io_lib.write_tiff(fov_outpath, img)
