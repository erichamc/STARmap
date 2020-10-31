"""Library for doing cuda-based deconvolution of cupy arrarys."""

import dask
import numpy as np
import xarray as xr

from starmap import io
from starmap import io_lib
from starmap import preprocess
from starmap import storage
from starmap import terastitcher_xml


def preprocess_stack(in_path, channels, out_path, psf_dirname, depth_psf_multiplier, deconv_iters, bg_subtract):
    """Copies over updated terastitcher XML files and returns dasks tasks to deconvolve a tiff stack."""

    # Read PSF once into memory and send to workers.
    # If each worker tries to read this, it overwhelms GCS.
    psf_arr = storage.read_array(psf_dirname).compute() if psf_dirname else None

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
                    if psf_arr is None:
                        psf_chn = None
                    else:
                        psf_chn = psf_arr.sel(channel=[channel])
                    task = dask.delayed(preprocess_file)(in_file, out_file, psf_chn, channel, depth_psf_multiplier,
                                                         deconv_iters, bg_subtract)
                else:
                    task = dask.delayed(io.copy)(in_file, out_file)
                tasks.append(task)

    return tasks


def preprocess_file(in_file, out_file, psf_arr, channel, deconv_depth_psf_multiplier, deconv_iters, bg_subtract):
    tiff_data = io_lib.read_tiff(in_file)

    tiff_arr = xr.DataArray(tiff_data[None, None],
                            dims=['round', 'channel', 'z', 'y', 'x'],
                            coords={'channel': [channel]})
    # With ~300 z-slices and a PSF 32x96x96 with multiplier of 1.3 (depth=124), this takes up 12GB on GPU.
    tiff_arr = tiff_arr.chunk({'y': 256, 'x': 256})

    deconv_arr = preprocess.preprocess(tiff_arr,
                                       psf_arr,
                                       deconv_depth_psf_multiplier=deconv_depth_psf_multiplier,
                                       deconv_iters=deconv_iters,
                                       tophat_selem=None,
                                       filter_sigma=None,
                                       bg_subtract=bg_subtract)

    # Cannot have multiple threads accessing GPU on the worker, so process each chunk sequentially
    # using 'synchronous'
    deconv_arr = deconv_arr.squeeze(['round', 'channel']).compute(scheduler='synchronous')

    deconv_data = deconv_arr.data.astype(np.uint16)
    io_lib.write_tiff(out_file, deconv_data, compress=1)
