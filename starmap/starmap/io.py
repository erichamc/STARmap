"""Low level filesystem calls, usable for both local and cloud filesystem."""

import glob as _glob
import logging
import os
import shutil
from urllib import request

from starmap import command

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


def makedirs(path, exist_ok=False):
    if is_gcs(path):
        gcs().makedirs(path, exist_ok=exist_ok)
    else:
        os.makedirs(path, exist_ok=exist_ok)


def rmtree(path, ignore_errors):
    if is_gcs(path):
        command.execute(["gsutil", "-mq", "rm", "-r", path])
    else:
        shutil.rmtree(path, ignore_errors)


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


def remove(path):
    if is_gcs(path):
        return gcs().rm(path)
    return os.remove(path)


def copy(src, dst, recursive=False):
    src_gcs = is_gcs(src)
    dst_gcs = is_gcs(dst)
    if src_gcs ^ dst_gcs:  # XOR
        logger.info("gsutil copy (recursive=%s) %s -> %s", recursive, src, dst)
        if recursive:
            command.execute(["gsutil", "-mq", "cp", "-r", src, dst])
        else:
            command.execute(["gsutil", "-mq", "cp", src, dst])
    elif src_gcs:  # Both on GCS
        logger.info("gcs copy (recursive=%s) %s -> %s", recursive, src, dst)
        gcs().copy(src, dst, recursive=recursive)
    else:
        logger.info("local copy (recursive=%s) %s -> %s", recursive, src, dst)
        if recursive:
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
