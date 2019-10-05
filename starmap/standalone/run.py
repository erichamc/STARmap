import argparse
import logging

from starmap.common import featurization
from starmap.common import io_lib
from starmap.common import parameters
from starmap.common import processing
from starmap.common import registration


def main(fov, data_dir, out_dir,
         chn_base, dataset, barcode_file, chn_to_dibase,
         raw_file_list, deconv_file_list,
         deconv_iters, psf_set, psf_size, psf_file_list):
    gene_to_barcode = io_lib.read_barcode_file(barcode_file)

    try:
        data = io_lib.read_deconv(deconv_file_list)
    except FileNotFoundError:
        raw_data = io_lib.read_raw_ims(raw_file_list)
        psfs = io_lib.read_psfs(psf_file_list)
        data = processing.deconvolve(raw_data, psfs, deconv_iters)
        io_lib.write_deconv(data, deconv_file_list)

    df_chn, df_rnd, data_reg = registration.register(data, chn_base)
    df_final = featurization.featurize(data_reg, gene_to_barcode, chn_to_dibase)

    logging.info('Writing output')
    io_lib.makedirs(out_dir, exist_ok=True)
    h5_file = f'{out_dir}/data.h5'
    df_chn.to_hdf(h5_file, 'within_chn_reg', mode='w')
    df_rnd.to_hdf(h5_file, 'across_chn_reg', mode='a')
    df_final.to_hdf(h5_file, 'features', mode='a')

    for rnd in range(data_reg.shape[0]):  #pylint: disable=unsubscriptable-object
        io_lib.write_imagej_tiff(data_reg[rnd], f'{out_dir}/data_{rnd}.tiff')
    logging.info('Done')


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y%m%d %H%M%S',
                        level=logging.INFO)
    global_params, fov_params_list, unknown_args = parameters.parse_args(description='STARmap stand-alone pipeline')
    if unknown_args:
        raise ValueError('Unknown command line arguments: %s' % unknown_args)
    for fov_params in fov_params_list:
        main(**global_params, **fov_params)
