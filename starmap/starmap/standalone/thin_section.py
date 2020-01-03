# NOTE: Assumes this script has full control of the machine and disks.  Do not allow
#       sharing -- it may cause clobbering/deleting of files on a shared disk (i.e. during cleanup)
#       or problems running on CPUs or using threads.  Be careful!

import argparse
import logging
import os
import subprocess

import dask
import dask.array as da
import h5py
import numpy as np
import skimage.io

from starmap.common import featurization
from starmap.common import io_lib
from starmap.common import registration


def run(fov, subdir, gcs):
    dataset_dir = '/media/ssd/data/raw/thinretroA4'
    psf_dir = '/media/ssd/data/psf'
    barcode_file = '/media/ssd/data/barcodes/picky_ofc_merged204_5base_barcodes.csv'
    output_dir = f'/media/ssd/data/{subdir}/thinretroA4/F{fov:03d}'

    os.makedirs(output_dir)

    if gcs:
        barcode_dir = os.path.dirname(barcode_file)

        os.makedirs(dataset_dir)
        os.makedirs(psf_dir)
        os.makedirs(barcode_dir)

        subprocess.run([
            'gsutil', '-m', 'cp', '-r', f'gs://starmap-dev/data/raw/thinretroA4/*_thinretroA4_F{fov:03d}.ims',
            dataset_dir
        ],
                       check=True)

        subprocess.run(['gsutil', '-m', 'cp', '-r', f'gs://starmap-dev/data/psf', psf_dir], check=True)
        subprocess.run(['gsutil', '-m', 'cp', '-r', 'gs://starmap-dev/data/barcodes', barcode_dir], check=True)

        # This copies any old artifacts from a previous round (i.e., deconvolution, registration)
        subprocess.run(
            ['gsutil', '-m', 'cp', '-r', f'gs://starmap-dev/data/{subdir}/thinretroA4/F{fov:03d}', output_dir],
            check=True)

    #_run(fov, dataset_dir, psf_dir, barcode_file, output_dir)
    subprocess.run(['cp', barcode_file, output_dir], check=True)
    subprocess.run(['cp', '/media/ssd/data/psf/fiji/PSF-Channel0-809nm-8px.tif', output_dir], check=True)
    subprocess.run(
        ['cp', f'/media/ssd/data/raw/thinretroA4/2019-10-18_16.09.49_thinretroA4_F{fov:03d}.ims', output_dir],
        check=True)

    if gcs:
        subprocess.run(
            ['gsutil', '-m', 'mv', '-r', output_dir, f'gs://starmap-dev/data/{subdir}/thinretroA4/F{fov:03d}'],
            check=True)
        subprocess.run(['rm', '-rf', dataset_dir], check=True)
        subprocess.run(['rm', '-rf', psf_dir], check=True)
        subprocess.run(['rm', '-rf', barcode_dir], check=True)


def _run(fov, dataset_dir, psf_dir, barcode_file, output_dir):
    dataset = 'thinretroA4'
    rounds = [
        '2019-10-18_16.09.49',
        '2019-10-19_01.16.04',
        #'2019-10-19_10.21.38',
        #'2019-10-19_20.13.20',
        #'2019-10-20_15.16.39',
        #'2019-10-21_15.24.35',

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

    convert_raw(dataset_dir, dataset, rounds, fov, psf_dir, output_dir)
    deconvolve_all(output_dir, deconvolve_iters)
    register(output_dir, chn_base)
    featurize(output_dir, gene_to_barcode, chn_to_dibase)


def convert_raw(dataset_dir, dataset, rounds, fov, psf_dir, output_dir, max_channel=None):
    data_raw = read_raw(dataset_dir, dataset, rounds, fov, max_channel)
    data_raw = data_raw[:, :, 40:, :512, :512]
    task_raw = write_zarr(output_dir, 'raw', data_raw)
    data_psfs = read_psfs(psf_dir)
    task_psfs = write_zarr(output_dir, 'psfs', da.from_array(data_psfs))
    dask.compute([task_raw, task_psfs])


def deconvolve_all(output_dir, deconvolve_iters):
    psfs = da.from_zarr(os.path.join(output_dir, 'psfs')).compute()
    data_raw = da.from_zarr(os.path.join(output_dir, 'raw')).rechunk((1, 1, -1, 512, 512))

    # Import these in this function, so we only load this library and setup the deconvolver if required.
    from flowdec import restoration as fd_restoration
    from flowdec import data as fd_data

    algo = fd_restoration.RichardsonLucyDeconvolver(n_dims=3).initialize()

    def deconvolve(img, psf, iters):
        acq = fd_data.Acquisition(data=img, kernel=psf)
        res = algo.run(acq, niter=iters)
        return res.data

    def deconvolve_chunk(chunk, block_info):
        # block_info[0] means first chunk being mapped over (we only have 1)
        # array-location index [1] means the 'channel' index
        chns = block_info[0]['array-location'][1]
        # Slice of (min, max) for the channel index.  Channel slices are size 1.
        # We just need the slice start.
        chn = chns[0]
        psf = psfs[chn]
        chunk_squeeze = np.squeeze(chunk, axis=(0, 1))
        chunk_deconv = deconvolve(chunk_squeeze, psf, deconvolve_iters)
        return np.expand_dims(chunk_deconv, axis=(0, 1))

    data_deconv = data_raw.map_overlap(deconvolve_chunk, depth=(0, 0, 32, 32, 32), dtype=np.float32)
    task_deconv = write_zarr(output_dir, 'deconv', data_deconv)
    dask.compute(task_deconv, num_workers=1)


def register(output_dir, chn_base):
    data_deconv = da.from_zarr(os.path.join(output_dir, 'deconv'))
    chunks = data_deconv.chunks
    data_deconv = data_deconv.compute()

    df_chn, df_rnd, data_eq, data_reg = registration.register(data_deconv, chn_base)

    task_eq = write_zarr(output_dir, 'eq', da.from_array(data_eq, chunks=chunks))
    task_reg = write_zarr(output_dir, 'reg', da.from_array(data_reg, chunks=chunks))
    dask.compute(task_eq, task_reg)

    write_df(output_dir, 'chn', df_chn)
    write_df(output_dir, 'rnd', df_rnd)


def featurize(output_dir, gene_to_barcode, chn_to_dibase):
    data_reg = da.from_zarr(os.path.join(output_dir, 'reg')).compute()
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
    filename = os.path.join(output_dir, stage + '.h5')
    df.to_hdf(filename, 'df')


if __name__ == '__main__':
    logging.basicConfig(format='%(asctime)s.%(msecs)03d %(levelname)-7s %(filename)-20s %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S',
                        level=logging.INFO)

    parser = argparse.ArgumentParser(description='STARmap thin-section pipeline')
    group = parser.add_argument_group('Required arguments')

    group.add_argument('--fov', type=int, required=True)
    group.add_argument('--subdir', type=str, required=True)
    group.add_argument('--gcs', action='store_true')

    args = parser.parse_args()

    run(args.fov, args.subdir, args.gcs)