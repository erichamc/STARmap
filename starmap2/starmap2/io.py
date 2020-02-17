"""Routines for reading and writing data."""
import glob as _glob
import os
import shutil
from urllib import request

import gcsfs
import imageio
from skimage.io import imread

_GCS = None


def gcs():
    global _GCS  # pylint: disable=global-statement
    if not _GCS:
        _GCS = gcsfs.GCSFileSystem()
    return _GCS


def is_local(fname):
    return not fname.startswith('gs://')


def is_gcs(fname):
    return fname.startswith('gs://')


def fopen(fname, mode):
    if is_gcs(fname):
        return gcs().open(fname, mode)
    if fname.startswith('http://') or fname.startswith('https://'):
        return request.urlopen(fname)  # Ignoring mode!
    return open(fname, mode)


def glob(path, **kwargs):
    if is_gcs(path):
        results = gcs().glob(path, **kwargs)
        return ['gs://' + r for r in results]
    return _glob.glob(path, **kwargs)


def join(path, *paths):
    if is_gcs(path):
        return gcs().pathsep.join([path] + list(paths))
    return os.path.join(path, *paths)


def makedirs(path, exist_ok=False):
    if is_gcs(path):
        gcs().makedirs(path, exist_ok=exist_ok)
    else:
        os.makedirs(path, exist_ok=exist_ok)


def rmtree(path, ignore_errors):
    if is_gcs(path):
        return gcs().rm(path, recursive=True)
    shutil.rmtree(path, ignore_errors)


def listdir(path):
    if is_gcs(path):
        prefix = path[5:] + '/'
        paths = []
        for result in gcs().listdir(path):
            name = result['name']
            assert name.startswith(prefix)
            base = name[len(prefix):]
            paths.append(base.rstrip('/'))
        return paths
    return os.listdir(path)


def dirname(path):
    if is_gcs(path):
        sep = gcs().pathsep
        return sep.join(path.split(sep)[:-1])
    return os.path.dirname(path)


def basename(path):
    if is_gcs(path):
        sep = gcs().pathsep
        return path.split(sep)[-1]
    return os.path.basename(path)


def exists(path):
    if is_gcs(path):
        return gcs().exists(path)
    return os.path.exists(path)


def remove(path):
    if is_gcs(path):
        return gcs().rm(path)
    return os.remove(path)


def read_tiff(path):
    if is_gcs(path):
        try:
            img_bytes = gcs().cat(path)
        except FileNotFoundError as error:
            raise FileNotFoundError('Could not open %s' % path) from error
        return imageio.core.asarray(imageio.volread(img_bytes, 'TIFF'))
    return imread(path)
