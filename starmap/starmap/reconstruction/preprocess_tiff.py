import dask

from starmap import io, io_lib, storage
from starmap.storage import terastitcher_xml

from . import preprocess, rescaling


def preprocess_tiff_stack(
    in_path,
    channels,
    out_path,
    zoom_xy,
    pixel_rescale_xy,
    pixel_step_z,
    psf_dirname,
    depth_psf_multiplier,
    deconv_iters,
    bg_subtract,
):
    """Copies over updated terastitcher XML files and returns dasks tasks to preprocess a tiff stack."""

    # Read PSF once into memory and send to workers.
    # If each worker tries to read this, it overwhelms GCS.
    psf_full = storage.read_array(psf_dirname).compute() if psf_dirname else None

    tasks = []
    for channel_dir in io.listdir(in_path):

        channel = int(channel_dir[3:])  # e.g., CH_1

        in_subdir = io.join(in_path, channel_dir)
        out_subdir = io.join(out_path, channel_dir)
        io.makedirs(out_subdir, exist_ok=True)

        for filename in io.listdir(in_subdir):
            in_file = io.join(in_subdir, filename)
            out_file = io.join(out_subdir, filename)

            if in_file.endswith(".xml"):
                xml_data = io.fopen(in_file, "r").read()
                xml_data = terastitcher_xml.update_dir(xml_data, out_subdir)
                io.fopen(out_file, "w").write(xml_data)
            else:
                if channel in channels:
                    psf = None
                    if psf_full is not None:
                        psf = psf_full.sel(channel=channel)
                    task = dask.delayed(preprocess_tiff)(
                        in_file,
                        out_file,
                        zoom_xy.get(channel),
                        pixel_rescale_xy,
                        pixel_step_z,
                        psf,
                        depth_psf_multiplier,
                        deconv_iters,
                        bg_subtract,
                    )
                else:
                    task = dask.delayed(io.copy)(in_file, out_file)
                tasks.append(task)

    return tasks


def preprocess_tiff(
    in_file,
    out_file,
    zoom_xy,
    pixel_rescale_xy,
    pixel_step_z,
    deconv_psf,
    deconv_depth_psf_multiplier,
    deconv_iters,
    bg_subtract,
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
        deconv_psf=deconv_psf,
        deconv_depth_psf_multiplier=deconv_depth_psf_multiplier,
        deconv_iters=deconv_iters,
        tophat_selem=None,
        filter_sigma=None,
        bg_subtract=bg_subtract,
    )

    # Cannot have multiple threads accessing GPU on the worker, so process each chunk sequentially
    # using 'synchronous'
    result = result.compute(scheduler="synchronous")
    result = result.astype(raw_data.dtype)
    io_lib.write_tiff(out_file, result, compression=("DEFLATE", 1))
