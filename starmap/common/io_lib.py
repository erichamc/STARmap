import csv
import io
import logging
import os

import h5py
import numpy as np
import skimage

from .file_lib import File
from .file_lib import makedirs as _makedirs


class ImageCollectionNotFound(Exception):
    pass


def makedirs(dirname, exist_ok=False):
    _makedirs(dirname, exist_ok=exist_ok)

def read_barcode_file(filename):
    with File(filename, 'r') as f:
        return [(r['Gene'], 'C' + r['Barcode'] + 'C') for r in csv.DictReader(f)]

def read_raw_ims(filename_list):
    logging.info('Reading in raw IMS files')
    data_list = []
    for filename in filename_list:
        chn_list = []
        with File(filename, 'rb') as f:
            with h5py.File(f, 'r') as hf:
                logging.info(f'  Reading {filename}')
                # Hack to skip extra empty z-slices present in IMS files
                z_bytes = hf['DataSetInfo/Image'].attrs['Z']
                z_max = int(z_bytes.tostring())

                chn_list = []
                while True:  # Read all channels
                    chn = len(chn_list)
                    name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
                    try:
                        img = hf[name]
                    except KeyError:
                        break
                    img = img[0:z_max,960:1088,960:1088]  # TODO: Remove slicing
                    chn_list.append(img)
        data_list.append(np.stack(chn_list))
    result = np.stack(data_list)
    logging.info('  Shape: %s', result.shape)
    return result

def read_deconv(filename_list):
    return np.stack([read_imagej_tiff(f) for f in filename_list])

def write_deconv(data, filename_list):
    assert data.shape[0] == len(filename_list)
    for data_rnd, filename in zip(data, filename_list):
        write_imagej_tiff(data_rnd, filename)

def read_psfs(filename_list):
    # Use normal imread function, not read_imagej_tiff, because these are stored in zyx only.
    return np.stack([read_tiff(f) for f in filename_list])

def read_tiff(filename):
    with File(filename, 'rb') as f:
        return skimage.io.imread(f, plugin='tifffile')

def read_imagej_tiff(filename):
    data_imagej = read_tiff(filename)

    assert len(data_imagej.shape) == 4, 'read_tiff only reads 4-d images'
    sz, sc, sy, sx = data_imagej.shape
    shape_data = sc, sz, sy, sx
    data = np.zeros(shape_data, dtype=data_imagej.dtype)
    for c in range(sc):
        for z in range(sz):
            data[c, z] = data_imagej[z, c]
    return data

def write_imagej_tiff(data, filename):
    assert len(data.shape) == 4, 'write_tiff only reads 4-d images'
    sc, sz, sy, sx = data.shape
    shape_imagej = (sz, sc, sy, sx)
    data_imagej = np.zeros(shape_imagej, dtype=data.dtype)
    for z in range(sz):
        for c in range(sc):
            data_imagej[z, c] = data[c, z]

    # Tiff file writing requires seeks, which are not allowed on the file objects created by the
    # gcsfs library in write mode.  Instead, write to in-memory buffer and then stream to file.
    bytes_io = io.BytesIO()
    skimage.io.imsave(bytes_io, data_imagej, plugin='tifffile', imagej=True)
    bytes_io.seek(0)  # Need to rewind buffer to the start

    makedirs(os.path.dirname(filename), exist_ok=True)
    with File(filename, 'wb') as f:
        f.write(bytes_io.read())
