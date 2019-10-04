import logging
import numpy as np
import pipeline

import sys
sys.path.append('../..')
from common import parameters

def main(fov, rnd_base, chn_base,
         data_dir, out_dir,
         dataset, barcode_pattern, chn_to_dibase,
         raw_pattern, deconv_pattern,
         deconv_iters, psf_set, psf_size, psf_pattern):

    pipeline.MicroscopeSetup.insert1([1, 'test_setup'])
    for index, psf_file in enumerate(psf_pattern):
        pipeline.MicroscopeSetup.Psf.insert1([1, index, psf_file])

    pipeline.ImageCollection.insert1([1, dataset])
    pipeline.ImageCollection.Fov.insert1([1, 45])
    for index, raw_file in enumerate(raw_pattern):
        pipeline.ImageCollection.Round.insert1([1, 45, index, raw_file])


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    params, unused_args = parameters.get()
    main(**params)