"""Library of methods for converting files to/from our in-memory data structures."""
import csv
import logging
import os
import shutil
import subprocess
import tempfile

import dask.array as da
import h5py
import numpy as np
import skimage
from deprecated import deprecated

from starmap.common import os_lib


def read_barcode_file(filename):
    """Read a file with mappings between gene and barcode."""
    with open(filename, 'r') as barcode_file:
        return [(r['Gene'], 'C' + r['Barcode'] + 'C') for r in csv.DictReader(barcode_file)]


@deprecated(reason='Use read_ims')
def read_raw_ims(filename_list, chn_max=None, xy_slice=slice(None)):
    logging.info('Reading in raw IMS files')
    data_list = []
    for filename in filename_list:
        chn_list = []
        logging.info('  Reading %s', filename)
        with CachedFile(filename, 'rb') as cached_file:
            with h5py.File(cached_file, 'r') as h5_file:

                # IMS files are padded with empty z-slices.  Need to find the
                # actual z-extent from the metadata.
                # TODO: This is likely true for x/y-extent.
                z_bytes = h5_file['DataSetInfo/Image'].attrs['Z']
                z_max = int(z_bytes.tostring())
                slices = (slice(0, z_max), xy_slice, xy_slice)

                chn_list = []
                while chn_max is None or len(chn_list) < chn_max:  # Read all channels
                    chn = len(chn_list)
                    name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
                    try:
                        img = h5_file[name]
                    except KeyError:
                        break
                    img = img[slices]
                    chn_list.append(img)
        data_list.append(np.stack(chn_list))
    result = np.stack(data_list)
    logging.info('  Shape: %s', result.shape)
    return result


def read_ims_stack(filename_list):
    data_list = []
    for filename in filename_list:
        h5_file = h5py.File(filename, 'r')
        data_list.append(read_ims_file_da(h5_file))
    return da.stack(data_list)


def read_tiff_stack(filename_list):
    # Use normal imread function, not read_imagej_tiff, because these are stored in zyx only.
    return np.stack([skimage.io.imread(f, plugin='tifffile') for f in filename_list])


# def read_ims(filename):
#     logging.info('Reading in raw IMS file: %s', filename)
#     with h5py.File(filename, 'r') as h5_file:
#         return read_ims_file_da(h5_file)


def get_shape_zyx(h5_file):
    def get_attr(attr):
        """Get the integer value of an attribute."""
        attr_bytes = h5_file['DataSetInfo/Image'].attrs[attr]
        return int(attr_bytes.tostring())

    z_max = get_attr('Z')
    y_max = get_attr('Y')
    x_max = get_attr('X')
    return z_max, y_max, x_max


# def read_ims_file(h5_file):
#     z_max, y_max, x_max = get_shape_zyx(h5_file)
#     chn_list = []
#     while True:
#         chn = len(chn_list)
#         name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
#         try:
#             img = h5_file[name]
#         except KeyError:
#             break
#         chn_list.append(img)
#     return np.stack(chn_list)[:z_max, :y_max, :x_max]


def read_ims_file_da(h5_file, max_channel=None):
    z_max, y_max, x_max = get_shape_zyx(h5_file)
    chn_list = []
    while True:
        chn = len(chn_list)
        if max_channel is not None and chn > max_channel:
            break
        name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
        try:
            img = da.from_array(h5_file[name])
        except KeyError:
            break
        img = img[:z_max, :y_max, :x_max]
        chn_list.append(img)
    return da.stack(chn_list)


@deprecated(reason='Use read_ims')
def read_ims_and_dims(filename):
    """Reads a single IMS filename and returns the multi-channel data and voxel size."""
    logging.info('Reading in raw IMS file: %s', filename)
    with h5py.File(filename, 'r') as h5_file:
        img_info = h5_file['DataSetInfo/Image']
        # The next two lambas convert from byte-array data stored in the IMS files.
        conv_int = lambda x: int(img_info.attrs[x].tostring())
        conv_flt = lambda x: float(img_info.attrs[x].tostring())
        voxel_size_nm = np.zeros(3, np.float64)
        slices = []
        for dim_index, dim_name in enumerate(['X', 'Y', 'Z']):
            extent = conv_flt('ExtMax%d' % dim_index) - conv_flt('ExtMin%d' % dim_index)
            pixels = conv_int(dim_name)
            # TODO: Extract and use units (not always present?)
            voxel_size_nm[dim_index] = 1000 * extent / pixels
            slices.append(slice(0, pixels))

        # Reverse these to conform to our standard z, y, x ordering.
        voxel_size_nm = list(reversed(voxel_size_nm))
        slices = list(reversed(slices))

        chn_list = []
        while True:
            chn = len(chn_list)
            name = f'DataSet/ResolutionLevel 0/TimePoint 0/Channel {chn}/Data'
            try:
                img = h5_file[name]
            except KeyError:
                break
            img = img[tuple(slices)]
            chn_list.append(img)

    return np.stack(chn_list), voxel_size_nm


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
    with CachedFile(filename, 'rb') as cached_file:
        return skimage.io.imread(cached_file, plugin='tifffile')


def read_imagej_tiff(filename):
    data = read_tiff(filename)
    assert len(data.shape) == 4, 'read_tiff only reads 4-d images'
    # Not sure how the tiffile reader gets the ordering it does.  Need to move
    # channel to being the first axes for our pipeline.
    # sz, sy, sx, sc -> sc, sz, sy, sx
    return np.moveaxis(data, -1, 0)


def write_imagej_tiff2(data, filename):
    assert len(data.shape) == 4, 'write_tiff only reads 4-d images'
    # ImageJ wants tiffs formatted with channel/z swapped compared to our data layout.
    # sc, sz, sy, sx -> sz, sc, sy, sx
    data_imagej = np.moveaxis(data, 0, 1)
    skimage.io.imsave(filename, data_imagej, plugin='tifffile', imagej=True)


@deprecated(reason='Use write_imagej_tiff2')
def write_imagej_tiff(data, filename):
    assert len(data.shape) == 4, 'write_tiff only reads 4-d images'
    # ImageJ wants tiffs formatted with channel/z swapped compared to our data layout.
    # sc, sz, sy, sx -> sz, sc, sy, sx
    data_imagej = np.moveaxis(data, 0, 1)
    with CachedFile(filename, 'wb') as cached_file:
        skimage.io.imsave(cached_file, data_imagej, plugin='tifffile', imagej=True)


STORAGE_CACHE_DIR = 'gcs_cache'
_STORAGE_CLIENT = None


def get_storage_client():
    global _STORAGE_CLIENT  # pylint: disable=global-statement
    if not _STORAGE_CLIENT:
        from google.cloud import storage  # pylint: disable=import-outside-toplevel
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
            path = gcs_full_path[split + 1:]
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
                # TODO: handle existing file with same name as dirname.
                if not os.path.isdir(dirname):
                    os.makedirs(dirname, exist_ok=True)
                print('Opening for write: %s' % fname)
            self.file_obj = open(fname, mode)

    def __enter__(self):
        return self.file_obj

    def __exit__(self, exc_type, exc_value, traceback):
        self.file_obj.close()
        if self.blob:  # GCS write mode
            logging.info('Uploading %s', self.local_fname)
            self.blob.upload_from_filename(self.local_fname)


class FileLevel:
    """Abstracts away file locations from external systems, like GCS.

    Use the `filename_map` member to access a mapping from the original filename
    to the working filename.

    GCS files are copied to a local working directory, which is deleted once
    this context manager exists.
    """
    class TempWrapper:
        def __init__(self, basedir):
            self.temp_dir = tempfile.mkdtemp(dir=basedir)
            self.filename_map = {}

    def __init__(self, basedir, filename_list, force_transfer=True, cleanup=True):
        self.temp_wrapper = FileLevel.TempWrapper(basedir)
        self.cleanup = cleanup
        transfers = set()
        basenames = set()
        for filename in filename_list:
            if os_lib.isgcs(filename) or force_transfer:
                basename = os_lib.basename(filename)
                if basename is basenames:
                    raise ValueError(f'Retreiving multiple files with same basename: {basename}')
                basenames.add(basename)
                transfers.add(filename)
                self.temp_wrapper.filename_map[filename] = os.path.join(self.temp_wrapper.temp_dir, basename)
            else:
                self.temp_wrapper.filename_map[filename] = filename

        if transfers:
            logging.info('Copying data to local directory: %s', self.temp_wrapper.temp_dir)
            cmd = ['gsutil', '-m', 'cp'] + list(transfers) + [self.temp_wrapper.temp_dir]
            subprocess.run(cmd, check=True)

    def __enter__(self):
        return self.temp_wrapper

    def __exit__(self, exc_type, exc_value, traceback):
        if self.cleanup:
            shutil.rmtree(self.temp_wrapper.temp_dir)
