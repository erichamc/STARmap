"""Routines for reading and writing data."""
import glob
import os
import shutil
from urllib import request

import gcsfs

_GCS = None


def gcs():
    global _GCS  # pylint: disable=global-statement
    if not _GCS:
        _GCS = gcsfs.GCSFileSystem()
    return _GCS


def sm_open(fname, mode):
    if fname.startswith('gs://'):
        return gcs().open(fname, mode)
    if fname.startswith('http://') or fname.startswith('https://'):
        return request.urlopen(fname)  # Ignoring mode!
    return open(fname, mode)


def sm_glob(path, **kwargs):
    if path.startswith('gs://'):
        results = gcs().glob(path, **kwargs)
        return ['gs://' + r for r in results]
    return glob.glob(path, **kwargs)


def sm_join(path, *paths):
    if path.startswith('gs://'):
        return gcs().pathsep.join([path] + list(paths))
    return os.path.join(path, *paths)


def sm_makedirs(path, exist_ok=False):
    if path.startswith('gs://'):
        gcs().makedirs(path, exist_ok=exist_ok)
    else:
        os.makedirs(path, exist_ok=exist_ok)


def sm_rmtree(path, ignore_errors):
    if path.startswith('gs://'):
        return gcs().rm(path, recursive=True)
    shutil.rmtree(path, ignore_errors)


def sm_listdir(path):
    if path.startswith('gs://'):
        return gcs().listdir(path)
    return os.listdir(path)


def sm_dirname(path):
    if path.startswith('gs://'):
        sep = gcs().pathsep
        return sep.join(path.split(sep)[:-1])
    return os.path.dirname(path)


def sm_basename(path):
    if path.startswith('gs://'):
        sep = gcs().pathsep
        return path.split(sep)[-1]
    return os.path.basename(path)
