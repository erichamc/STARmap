"""Low level filesystem calls, usable for both local and cloud filesystem."""

import glob as _glob
import logging
import os
from urllib import request

logger = logging.getLogger(__name__)


def gcs():
    import gcsfs

    return gcsfs.GCSFileSystem()


def is_local(fname):
    return not fname.startswith("gs://")


def is_gcs(fname):
    return fname.startswith("gs://")


def fopen(fname, mode):
    logger.debug("Opening file %s", fname)
    if is_gcs(fname):
        try:
            return gcs().open(fname, mode)
        except FileNotFoundError:
            raise FileNotFoundError(fname)
    if fname.startswith("http://") or fname.startswith("https://"):
        return request.urlopen(fname)  # Ignoring mode!
    return open(fname, mode)


def glob(path, **kwargs):
    if is_gcs(path):
        results = gcs().glob(path, **kwargs)
        return ["gs://" + r for r in results]
    return _glob.glob(path, **kwargs)


def join(path, *paths):
    if is_gcs(path):
        return gcs().sep.join([path] + list(paths))
    return os.path.join(path, *paths)


def listdir(path):
    if is_gcs(path):
        prefix = path[5:] + "/"
        paths = []
        for result in gcs().listdir(path):
            name = result["name"]
            assert name.startswith(prefix)
            base = name[len(prefix) :]
            paths.append(base.rstrip("/"))
        return paths
    return os.listdir(path)


def dirname(path):
    if is_gcs(path):
        separator = gcs().sep
        return separator.join(path.split(separator)[:-1])
    return os.path.dirname(path)


def basename(path):
    if is_gcs(path):
        separator = gcs().sep
        return path.split(separator)[-1]
    return os.path.basename(path)


def exists(path):
    if is_gcs(path):
        return gcs().exists(path)
    return os.path.exists(path)


def read_array(path):
    import xarray as xr

    path_orig = path
    if is_gcs(path):
        path = gcs().get_mapper(path)

    try:
        obj = xr.open_zarr(path)
    except ValueError as err:
        raise ValueError(
            'Failed attempt to read data array from zarr at path: "%s"' % path_orig
        ) from err

    var_names = list(obj.keys())
    assert len(var_names) == 1, 'Found more than 1 data array: %s at "%s"' % (
        var_names,
        path_orig,
    )

    return obj[var_names[0]]
