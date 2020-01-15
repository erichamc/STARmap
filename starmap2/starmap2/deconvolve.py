"""Library for deconvolving large image stacks."""

import logging
import time

import dask.array as da


def deconvolve_stack(data, psfs, iters=20):
    data_deconv = []
    for data_rnd in data:
        data_deconv_rnd = []
        for chn, psf in enumerate(psfs):
            psf_half_shape = (psf.shape[0] // 2, psf.shape[1] // 2, psf.shape[2] // 2)
            data_chn = data_rnd[chn].rechunk((-1, 512, 512))
            data_deconv_chn = data_chn.map_overlap(deconvolve_chunk, depth=psf_half_shape, psf=psf, iters=iters)
            data_deconv_rnd.append(data_deconv_chn)
        data_deconv.append(da.stack(data_deconv_rnd))
    return da.stack(data_deconv)


def deconvolve_chunk(chunk, psf, iters):
    # Wait to load flowdec here, instead of globally, since it does a bunch of work on load.
    # It is possibly we may not need to do deconvolution.
    from flowdec import restoration as fd_restoration  # pylint: disable=import-outside-toplevel
    from flowdec import data as fd_data  # pylint: disable=import-outside-toplevel
    start = time.time()
    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()
    acq = fd_data.Acquisition(data=chunk, kernel=psf)
    res = algo.run(acq, niter=iters)
    end = time.time()
    logging.info('...done in %.1f seconds', end - start)
    return res.data
