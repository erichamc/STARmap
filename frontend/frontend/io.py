"""Low level filesystem calls, usable for both local and cloud filesystem."""

import os
from urllib import request

_GCS = None


def gcs():
    global _GCS  # pylint: disable=global-statement
    if not _GCS:
        import gcsfs  # pylint: disable=import-outside-toplevel
        _GCS = gcsfs.GCSFileSystem(cache_timeout=1)  # Limited caching.  Always get fresh results.
    return _GCS


def is_gcs(fname):
    return fname.startswith('gs://')


def fopen(fname, mode):
    if is_gcs(fname):
        try:
            return gcs().open(fname, mode)
        except FileNotFoundError:
            raise FileNotFoundError(fname)
    if fname.startswith('http://') or fname.startswith('https://'):
        return request.urlopen(fname)  # Ignoring mode!
    return open(fname, mode)


def join(path, *paths):
    if is_gcs(path):
        return gcs().sep.join([path] + list(paths))
    return os.path.join(path, *paths)
