# NOTE: Assumes this script has full control of the machine and disks.  Do not allow
#       sharing -- it may cause clobbering/deleting of files on a shared disk (i.e. during cleanup)
#       or problems running on CPUs or using threads.  Be careful!

import argparse
import logging
import os
import shutil
import subprocess

import dask
import dask.array as da
import h5py
import numpy as np
import skimage.io

from starmap.common import featurization
from starmap.common import io_lib
from starmap.common import registration


def run(fov, subdir, gcs, do_convert, do_deconvolve, do_register, do_featurize):
    if gcs:
        base_dir = f'/media/ssd/data/F{fov:03d}'
        shutil.rmtree(base_dir, ignore_errors=True)

        dataset_dir = f'{base_dir}/raw/thinretroA4'

        os.makedirs(base_dir)
        if do_convert:
            os.makedirs(dataset_dir)
            subprocess.run([
                'gsutil', '-m', 'cp', '-r', f'gs://starmap-dev/data/raw/thinretroA4/*_thinretroA4_F{fov:03d}.ims',
                dataset_dir
            ],
                           check=True)
        if do_deconvolve:
            subprocess.run(['gsutil', '-m', 'cp', '-r', 'gs://starmap-dev/data/psf', base_dir], check=True)
        subprocess.run(['gsutil', '-m', 'cp', '-r', 'gs://starmap-dev/data/barcodes', base_dir], check=True)

        psf_dir = f'{base_dir}/psf'
        barcode_file = f'{base_dir}/barcodes/picky_ofc_merged204_5base_barcodes.csv'
        output_dir = f'gs://starmap-dev/data/{subdir}/thinretroA4/F{fov:03d}'
    else:
        dataset_dir = '/media/ssd/data/raw/thinretroA4'
        psf_dir = '/media/ssd/data/psf'
        barcode_file = '/media/ssd/data/barcodes/picky_ofc_merged204_5base_barcodes.csv'
        output_dir = f'/media/ssd/data/{subdir}/thinretroA4/F{fov:03d}'

    _run(fov, dataset_dir, psf_dir, barcode_file, output_dir, do_convert, do_deconvolve, do_register, do_featurize)

    if gcs:
        shutil.rmtree(base_dir)


def _run(fov, dataset_dir, psf_dir, barcode_file, output_dir, do_convert, do_deconvolve, do_register, do_featurize):
    dataset = 'thinretroA4'
    rounds = [
        '2019-10-18_16.09.49',
        '2019-10-19_01.16.04',
        '2019-10-19_10.21.38',
        '2019-10-19_20.13.20',
        '2019-10-20_15.16.39',
        '2019-10-21_15.24.35',

        # '2019-10-22_00.30.08',
        # # '2019-10-22_09.37.14',
    ]
    chn_base = 0
    deconvolve_iters = 20
    chn_to_dibase = {
        0: ['CT', 'AG', 'TC', 'GA'],
        1: ['GT', 'TG', 'AC', 'CA'],
        2: ['AT', 'CG', 'GC', 'TA'],
        3: ['TT', 'GG', 'CC', 'AA'],
    }
    gene_to_barcode = io_lib.read_barcode_file(barcode_file)

    if do_convert:
        data_raw, data_psfs = convert_raw(dataset_dir, dataset, rounds, fov, psf_dir, output_dir)
    elif do_deconvolve:
        data_raw = da.from_zarr(os.path.join(output_dir, 'raw'))
        data_psfs = da.from_zarr(os.path.join(output_dir, 'psfs')).compute()

    if do_deconvolve:
        data_deconv = deconvolve_all(output_dir, deconvolve_iters, data_raw, data_psfs)
    elif do_register:
        data_deconv = da.from_zarr(os.path.join(output_dir, 'deconv')).compute()

    if do_register:
        data_reg = register(output_dir, chn_base, data_deconv)
    elif do_featurize:
        data_reg = da.from_zarr(os.path.join(output_dir, 'reg')).compute()

    if do_featurize:
        featurize(output_dir, gene_to_barcode, chn_to_dibase, data_reg)


def convert_raw(dataset_dir, dataset, rounds, fov, psf_dir, output_dir, max_channel=None):
    data_raw = read_raw(dataset_dir, dataset, rounds, fov, max_channel)
    # data_raw = data_raw[:, :, 40:, :512, :512]
    task_raw = write_zarr(output_dir, 'raw', data_raw)
    data_psfs = read_psfs(psf_dir)
    task_psfs = write_zarr(output_dir, 'psfs', da.from_array(data_psfs))
    dask.compute([task_raw, task_psfs])
    return data_raw, data_psfs


def deconvolve_all(output_dir, deconvolve_iters, data_raw, data_psfs):
    data_raw = data_raw.rechunk((1, 1, -1, 256, 256))

    def deconvolve_chunk(chunk, block_info):
        # Import these in this function, so we only load this library and setup the deconvolver if required.
        from flowdec import restoration as fd_restoration
        from flowdec import data as fd_data

        # block_info[0] means first chunk being mapped over (we only have 1)
        # array-location index [1] means the 'channel' index
        chns = block_info[0]['array-location'][1]
        # Slice of (min, max) for the channel index.  Channel slices are size 1.
        # We just need the slice start.
        chn = chns[0]
        psf = data_psfs[chn]
        chunk_squeeze = np.squeeze(chunk, axis=(0, 1))

        algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()
        acq = fd_data.Acquisition(data=chunk_squeeze, kernel=psf)
        res = algo.run(acq, niter=deconvolve_iters)
        return np.expand_dims(res.data, axis=(0, 1))

    data_deconv = data_raw.map_overlap(deconvolve_chunk, depth=(0, 0, 32, 32, 32), dtype=np.float32)
    task_deconv = write_zarr(output_dir, 'deconv', data_deconv)
    data_deconv, _ = dask.compute(data_deconv, task_deconv, num_workers=1)
    return data_deconv


def register(output_dir, chn_base, data_deconv):
    df_chn, df_rnd, data_eq, data_reg = registration.register(data_deconv, chn_base)
    print('Writing registration output')

    task_eq = write_zarr(output_dir, 'eq', da.from_array(data_eq, chunks=(1, -1, -1, 512, 512)))
    task_reg = write_zarr(output_dir, 'reg', da.from_array(data_reg, chunks=(1, -1, -1, 512, 512)))
    dask.compute(task_eq, task_reg)
    print('-- Done writing images')

    write_df(output_dir, 'chn', df_chn)
    write_df(output_dir, 'rnd', df_rnd)
    print('-- Done writing offsets')

    return data_reg


def featurize(output_dir, gene_to_barcode, chn_to_dibase, data_reg):
    df_intensity, df_final = featurization.featurize(data_reg, gene_to_barcode, chn_to_dibase)
    write_df(output_dir, 'intensity', df_intensity)
    write_df(output_dir, 'final', df_final)


def read_raw(dataset_dir, dataset, rounds, fov, max_channel=None):
    data = []
    for rnd in rounds:
        fname = '%s_%s_F%03d.ims' % (rnd, dataset, fov)
        fname = os.path.join(dataset_dir, fname)
        logging.info('Reading file %s', fname)
        h5_file = h5py.File(fname, 'r')
        data.append(io_lib.read_ims_file_da(h5_file, max_channel))
    return da.stack(data)


def read_psfs(psf_dir):
    psf_list = [
        'fiji/PSF-Channel0-809nm-64px.tif',
        'fiji/PSF-Channel1-594nm-64px.tif',
        'fiji/PSF-Channel2-685nm-64px.tif',
        'fiji/PSF-Channel3-521nm-64px.tif',
    ]
    return np.stack([skimage.io.imread(os.path.join(psf_dir, f), plugin='tifffile') for f in psf_list])


def read_zarr(output_dir, stage):
    dirname = os.path.join(output_dir, stage)
    return da.from_zarr(dirname)


def write_zarr(output_dir, stage, arr):
    dirname = os.path.join(output_dir, stage)
    return arr.to_zarr(dirname, compute=False, compression='gzip', overwrite=True)


def write_df(output_dir, stage, df):
    filename = os.path.join(output_dir, stage + '.csv')
    if filename.startswith('gs://'):
        import gcsfs
        fs = gcsfs.GCSFileSystem()
        f = fs.open(filename, 'w')
    else:
        f = open(filename, 'w')
    df.to_csv(f)
    f.close()


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='STARmap thin-section pipeline')
    group = parser.add_argument_group('Required arguments')

    group.add_argument('--fov', type=int, required=True)
    group.add_argument('--subdir', type=str, required=True)

    group.add_argument('--gcs', action='store_true')

    group.add_argument('--do_convert', action='store_true')
    group.add_argument('--do_deconvolve', action='store_true')
    group.add_argument('--do_register', action='store_true')
    group.add_argument('--do_featurize', action='store_true')

    args = parser.parse_args()

    run(args.fov, args.subdir, args.gcs, args.do_convert, args.do_deconvolve, args.do_register, args.do_featurize)
