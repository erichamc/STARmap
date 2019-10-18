import logging
import time

import numpy as np

def deconvolve(data, psfs, iters):
    # Wait to load flowdec here, instead of globally, since it does a bunch of work on load.
    # It is possibly we may not need to do deconvolution.
    from flowdec import restoration as fd_restoration
    from flowdec import data as fd_data
    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()
    deconv = np.zeros_like(data)
    for rnd in range(data.shape[0]):
        for chn in range(data.shape[1]):
            img = data[rnd][chn]
            psf = psfs[chn]
            logging.info('Deconvolution start round=%d channel=%d', rnd, chn)
            start = time.time()
            acq = fd_data.Acquisition(data=img, kernel=psf)
            res = algo.run(acq, niter=iters)
            deconv[rnd][chn] = res.data
            end = time.time()
            logging.info('...done in %.1f seconds', end - start)
    return deconv
