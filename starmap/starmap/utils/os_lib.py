"""Low level filesystem calls, usable for both local and cloud filesystem."""

import glob as _glob
import logging
import os
import re
import shutil
from urllib import request
import subprocess

from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from starmap.utils import command_lib


logger = logging.getLogger(__name__)


def gcs():
    import gcsfs

    return gcsfs.GCSFileSystem()


def is_local(fname):
    return not fname.startswith("gs://")


def is_gcs(fname):
    return fname.startswith("gs://")


def split_gcs(path):
    match = re.match("gs://([^/]*)/(.*)", path)
    if not match:
        raise ValueError("Could not parse as gcs bucket %s" % path)
    return match.groups()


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
        command_lib.execute(["gsutil", "-mq", "rm", "-r", path])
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

# Not sure if there is any reason not to decorate this with a
# retry loop. Empirically gcloud seems to randomly fail on
# copies and succeeds on second attempt.
@retry(
    retry=(retry_if_exception_type(subprocess.CalledProcessError)),
    stop=stop_after_attempt(2),
    wait=wait_fixed(30),
    before_sleep=before_sleep_log(logger, logging.DEBUG),
)
def copy(src, dst):
    src_gcs = is_gcs(src)
    dst_gcs = is_gcs(dst)
    if src_gcs ^ dst_gcs:  # XOR
        logger.info("gsutil copy %s -> %s", src, dst)
        command_lib.execute(["gsutil", "-mq", "cp", src, dst])
    elif src_gcs:  # Both on GCS
        logger.info("gcs copy %s -> %s", src, dst)
        gcs().copy(src, dst)
    else:
        logger.info("local copy %s -> %s", src, dst)
        shutil.copy2(src, dst)
