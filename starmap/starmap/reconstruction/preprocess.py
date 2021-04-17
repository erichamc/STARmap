"""Library for doing background removal and deconvolution on parallel chunks."""
import logging

import dask
import numpy as np
import xarray as xr

from starmap import io, io_lib, storage, terastitcher_xml
from starmap import random_utils, utils
from . import deconvolution
from . import filters

logger = logging.getLogger(__name__)


class PreprocessError(Exception):
    """Error occurred in StarMap Preprocessing code."""


def preprocess_tiff_stack(
    in_path,
    channels,
    out_path,
    psf_dirname,
    depth_psf_multiplier,
    deconv_iters,
    bg_subtract,
):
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

            if in_file.endswith(".xml"):
                xml_data = io.fopen(in_file, "r").read()
                xml_data = terastitcher_xml.update_dir(xml_data, out_subdir)
                io.fopen(out_file, "w").write(xml_data)
            else:
                if channel in channels:
                    if psf_arr is None:
                        psf_chn = None
                    else:
                        psf_chn = psf_arr.sel(channel=[channel])
                    task = dask.delayed(preprocess_tiff)(
                        in_file,
                        out_file,
                        psf_chn,
                        channel,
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
    psf_arr,
    channel,
    deconv_depth_psf_multiplier,
    deconv_iters,
    bg_subtract,
):
    tiff_data = io_lib.read_tiff(in_file)

    tiff_arr = xr.DataArray(
        tiff_data[None, None],
        dims=["round", "channel", "z", "y", "x"],
        coords={"channel": [channel]},
    )

    deconv_arr = preprocess_image(
        tiff_arr,
        psf_arr,
        deconv_depth_psf_multiplier=deconv_depth_psf_multiplier,
        deconv_iters=deconv_iters,
        tophat_selem=None,
        filter_sigma=None,
        bg_subtract=bg_subtract,
    )

    # Cannot have multiple threads accessing GPU on the worker, so process each chunk sequentially
    # using 'synchronous'
    deconv_arr = deconv_arr.squeeze(["round", "channel"]).compute(
        scheduler="synchronous"
    )

    deconv_data = deconv_arr.data.astype(np.uint16)
    io_lib.write_tiff(out_file, deconv_data, compression=("DEFLATE", 5))


def preprocess_image(
    data,
    deconv_psf,
    deconv_depth_psf_multiplier,
    deconv_iters,
    tophat_selem,
    filter_sigma,
    bg_subtract,
):
    """Apply background filtering and run deconvolution on a dask.array.

    Parameters
    ----------
    data : xarray.DataArray with dimensions: round, channel, z, y, x.
        Data to filter and deconvolve.  The number of channels must equal the number of wavelengths in `deconv_psf`.
    deconv_psf : xarray.DataArray with dimensions: channel, z, y, x.
        Data for deconvolve multi-channel data.  The number of wavelengths must equal the number of channels in `data`.
    deconv_depth_psf_multiplier : int
        Number of PSF widths to include around a chunk's edges during deconvolution.
    deconv_iters : int
        Number of iterations to perform of the Richardson-Lucy deconvolution step.
    tophat_selem : 3d numpy.array
        Structuring element of the top-hat transform used in background estimation.
    filter_sigma : int or tuple of int
        Size of the Gaussian fiter to run on background estimate post-top-hat transform.
    bg_subtract: float
        Number to subtract from the image.  Used for camera noise.

    Returns
    -------
    data_preprocessed: xarray.DataArray shaped like `data`
    """

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.  To use the dask algorithm,
    # verify the dimensions are in the correct order.
    assert data.dims == ("round", "channel", "z", "y", "x")

    # Rechunk data so that each round-channel is processed independently.  The psf is also
    # chunked by channel, so that the map_overlap will broadcast it across all rounds.
    data = data.chunk({"round": 1, "channel": 1})

    if deconv_psf is not None:
        assert deconv_psf.dims == ("channel", "z", "y", "x")
        if data.sizes["channel"] != deconv_psf.sizes["channel"]:
            raise ValueError(
                "PSF wavelength size does not match data channel size\n%s\n%s"
                % (data.coords["channel"], deconv_psf.coords["channel"])
            )
        psf = deconv_psf.chunk({"channel": 1, "z": -1, "y": -1, "x": -1})

        # The deconvolution is an iterative algorithm using a PSF, which means a pixel
        # near a chunk edge can be affected by pixels many PSF-widths away.  The user must
        # empirically set this multiplier based on their data and PSF size.
        depth_z = int(psf.sizes["z"] * deconv_depth_psf_multiplier)
        depth_y = int(psf.sizes["y"] * deconv_depth_psf_multiplier)
        depth_x = int(psf.sizes["x"] * deconv_depth_psf_multiplier)
    else:
        psf = None
        depth_z = 0
        depth_y = 0
        depth_x = 0

    if tophat_selem is not None:
        # Note that selem has 3-d shape: no channel dimensions
        depth_z = max(depth_z, tophat_selem.shape[0])
        depth_y = max(depth_y, tophat_selem.shape[1])
        depth_x = max(depth_x, tophat_selem.shape[2])

    if filter_sigma is not None:
        if isinstance(filter_sigma, int):
            depth_z = max(depth_z, filter_sigma)
            depth_y = max(depth_y, filter_sigma)
            depth_x = max(depth_x, filter_sigma)
        else:
            depth_z = max(depth_z, filter_sigma[0])
            depth_y = max(depth_y, filter_sigma[1])
            depth_x = max(depth_x, filter_sigma[2])

    depth = (0, 0, depth_z, depth_y, depth_x)
    logger.info("preprocessing depth is set to %s", depth)

    data_da = data.data

    # Hardcoding to chunks of size 256.
    # TODO: get more intelligent about how big our chunking should be.
    # With ~300 z-slices and a PSF 32x96x96 with multiplier of 1.3 (depth=124), xy chunking of 256
    # takes up 12GB on GPU.
    desired_chunk = 256

    data_da = data_da.rechunk(
        {2: desired_chunk, 3: desired_chunk, 4: desired_chunk}, balance=True
    )

    result = utils.map_overlap_multi(
        func=preprocess_chunk,
        arr=data_da,
        aux=psf.data if psf is not None else None,
        depth=depth,
        boundary="reflect",
        dtype=data.dtype,
        deconv_iters=deconv_iters,
        tophat_selem=tophat_selem,
        filter_sigma=filter_sigma,
        bg_subtract=bg_subtract,
    )
    return xr.DataArray(
        result, dims=data.dims, coords=data.coords, name=data.name, attrs=data.attrs
    )


def preprocess_chunk(
    chunk, psf, deconv_iters, tophat_selem, filter_sigma, bg_subtract, block_info=None
):
    """Apply background removal followed by deconvolution for a single chunk.

    See `preprocess` for parameter descriptions.
    """
    import cupy as cp

    chunk_cp = cp.asarray(chunk.squeeze(axis=(0, 1)), dtype=np.float64)

    if bg_subtract is not None:
        if not isinstance(bg_subtract, bool):
            chunk_cp = cp.clip(chunk_cp - bg_subtract, 0)
        elif bg_subtract:
            seed = random_utils.info2seed(block_info, "preprocess")
            bg_est = filters.background(chunk, seed)
            chunk_cp = cp.clip(chunk_cp - bg_est, 0)

    if tophat_selem is not None:
        chunk_cp = filters.dots(chunk_cp, tophat_selem, filter_sigma)

    if psf is not None:
        psf_cp = cp.asarray(psf.squeeze(axis=0), dtype=np.float64)
        chunk_cp = deconvolution.deconvolve(chunk_cp, psf_cp, deconv_iters)

    chunk_cp = chunk_cp[None, None].astype(
        chunk.dtype
    )  # Add back in the round and channel dimensions.
    return cp.asnumpy(chunk_cp)
