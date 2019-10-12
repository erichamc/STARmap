import argparse
import logging
import os

from starmap.common import io_lib
from starmap.common import parameters
from starmap.common import processing
from starmap.common import registration


def main(fov, data_dir, out_dir, dataset, 
         raw_file_list, deconv_file_list,
         deconv_iters, psf_set, psf_size, psf_file_list):

    try:
        data = io_lib.read_deconv(deconv_file_list)
    except FileNotFoundError:
        raw_data = io_lib.read_raw_ims(raw_file_list)
        psfs = io_lib.read_psfs(psf_file_list)
        data = processing.deconvolve(raw_data, psfs, deconv_iters)
        io_lib.write_deconv(raw_data, deconv_file_list)

    # TODO: Move this variable into parameters.
    # TODO: Save parameter file with output.
    # TODO: Include psf info in filename.
    full_out_dir = os.path.join(out_dir, dataset)
    #os.makedirs(full_out_dir, exist_ok=True)
    h5_file = f'{full_out_dir}/data_{fov}.h5'

    df = registration.register_list([data_rnd[0] for data_rnd in data])

    cf_manager = io_lib.CachedFile(h5_file, 'wb')
    with cf_manager:
        local_fname = cf_manager.local_fname  # HACK
        df.to_hdf(local_fname, 'within_chn_reg', mode='w')



if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)
    global_params, fov_params_list, unknown_args = parameters.parse_args(description='STARmap stand-alone thick section pipeline')
    if unknown_args:
        raise ValueError('Unknown command line arguments: %s' % unknown_args)
    for fov_params in fov_params_list:
        main(**global_params, **fov_params)
