import csv
import io
import logging
import os

import h5py
import numpy as np
import skimage


def read_barcode_file(filename):
    with CachedFile(filename, 'r') as cf:
        return [(r['Gene'], 'C' + r['Barcode'] + 'C') for r in csv.DictReader(cf)]

def read_raw_ims(filename_list, chn_max=None, xy_slice=slice(None)):
    logging.info('Reading in raw IMS files')
    data_list = []
    for filename in filename_list:
        chn_list = []
        logging.info(f'  Reading {filename}')
        with CachedFile(filename, 'rb') as cf:
            with h5py.File(cf, 'r') as hf:

                # IMS files are padded with empty z-slices.  Need to find the
                # actual z-extent from the metadata.
                # TODO: This is likely true for x/y-extent.
                z_bytes = hf['DataSetInfo/Image'].attrs['Z']
                z_max = int(z_bytes.tostring())
                slices = (slice(0,z_max), xy_slice, xy_slice)

                chn_list = []
                while chn_max is None or len(chn_list) < chn_max:  # Read all channels
                    chn = len(chn_list)
                    name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
                    try:
                        img = hf[name]
                    except KeyError:
                        break
                    img = img[slices]
                    chn_list.append(img)
        data_list.append(np.stack(chn_list))
    result = np.stack(data_list)
    logging.info('  Shape: %s', result.shape)
    return result

def read_ims(filename):
    logging.info(f'Reading in raw IMS file: {filename}')
    with h5py.File(filename, 'r') as hf:
        # IMS files are padded with empty z-slices.  Need to find the
        # actual z-extent from the metadata.
        # TODO: This is likely true for x/y-extent, as well!
        z_bytes = hf['DataSetInfo/Image'].attrs['Z']
        z_max = int(z_bytes.tostring())
        chn_list = []
        while True: 
            chn = len(chn_list)
            name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
            try:
                img = hf[name]
            except KeyError:
                break
            img = img[:z_max]
            chn_list.append(img)
    return np.stack(chn_list)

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
    with CachedFile(filename, 'rb') as cf:
        return skimage.io.imread(cf, plugin='tifffile')

def read_imagej_tiff(filename):
    data = read_tiff(filename)
    assert len(data.shape) == 4, 'read_tiff only reads 4-d images'
    # Not sure how the tiffile reader gets the ordering it does.  Need to move
    # channel to being the first axes for our pipeline.
    # sz, sy, sx, sc -> sc, sz, sy, sx
    return np.moveaxis(data, -1, 0)

def write_imagej_tiff(data, filename):
    assert len(data.shape) == 4, 'write_tiff only reads 4-d images'
    # ImageJ wants tiffs formatted with channel/z swapped compared to our data layout.
    # sc, sz, sy, sx -> sz, sc, sy, sx
    data_imagej = np.moveaxis(data, 0, 1)
    with CachedFile(filename, 'wb') as cf:
        skimage.io.imsave(cf, data_imagej, plugin='tifffile', imagej=True)


STORAGE_CACHE_DIR = 'gcs_cache'
_STORAGE_CLIENT = None
def get_storage_client():
    global _STORAGE_CLIENT
    if not _STORAGE_CLIENT:
        from google.cloud import storage  # pylint: disable=no-name-in-module
        _STORAGE_CLIENT = storage.Client(project='starmap-251322')
    return _STORAGE_CLIENT


class CachedFile:

    def __init__(self, fname, mode):
        self.blob = None
        self.local_fname = None

        if fname.startswith('gs://'):
            gcs_full_path = fname[5:]

            split = gcs_full_path.find('/')
            bucket_name = gcs_full_path[:split]
            path = gcs_full_path[split+1:]
            self.local_fname = os.path.join(STORAGE_CACHE_DIR, gcs_full_path)

            bucket = get_storage_client().get_bucket(bucket_name)
            blob = bucket.blob(path)

            # TODO: Change os.path.exists to timestamp checks.
            if mode.find('r') >= 0:
                if not os.path.exists(self.local_fname):
                    if not blob.exists():
                        raise FileNotFoundError
                    os.makedirs(os.path.dirname(self.local_fname), exist_ok=True)
                    logging.info('Downloading %s to %s', fname, self.local_fname)
                    blob.download_to_filename(self.local_fname)
            else:
                logging.info('Creating %s for %s', self.local_fname, fname)
                if not os.path.exists(self.local_fname):
                    os.makedirs(os.path.dirname(self.local_fname), exist_ok=True)
                self.blob = blob

            self.file_obj = open(self.local_fname, mode)
        else:
            self.local_fname = fname
            if mode.find('w') >= 0:
                dirname = os.path.dirname(fname)
                if not os.path.isdir(dirname):  # TODO: handle existing file with same name as dirname.
                    os.makedirs(dirname, exist_ok=True)
                print('Opening for write: %s' % fname)
            self.file_obj = open(fname, mode)

    def __enter__(self):
        return self.file_obj

    def __exit__(self, type, value, traceback):
        self.file_obj.close()
        if self.blob:  # GCS write mode
            logging.info('Uploading %s', self.local_fname)
            self.blob.upload_from_filename(self.local_fname)
