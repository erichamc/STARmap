import dask

from starmap.storage import terastitcher_xml
from starmap.utils import io_lib, os_lib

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
):
    raw_data = io_lib.read_tiff(in_file)
    scaled_data = rescaling.rescale_image(
        raw_data,
        zoom_xy=zoom_xy,
        pixel_rescale_xy=pixel_rescale_xy,
        pixel_step_z=pixel_step_z,
    )
    result = preprocess.preprocess_image(
        scaled_data,
        bg_subtract=bg_subtract,
        tophat_selem=tophat_selem,
        tophat_filter_sigma=tophat_filter_sigma,
        deconv_psf=deconv_psf,
        deconv_iters=deconv_iters,
    )

    # Cannot have multiple threads accessing GPU on the worker, so process each chunk sequentially
    # using 'synchronous'
    result = result.compute(scheduler="synchronous")
    result = result.astype(raw_data.dtype)
    io_lib.write_tiff(out_file, result)
