"""Common I/O lib to abstract away underlying filesystem."""
# TODO: Combine this into a common io_lib for entire projectt
import glob as _glob
import os
import re

from starmap.common import io_lib

GCS_RE = re.compile(r'^gs://(?P<bucket>\S+?)/(?P<path>\S+)$')


def isgcs(filename):
    return GCS_RE.match(filename)


def listdir(dir_name):
    match = GCS_RE.match(dir_name)
    if match:
        bucket = match.group('bucket')
        path = match.group('path')
        if not path.endswith('/'):
            path += '/'
        storage_client = io_lib.get_storage_client()
        blobs = storage_client.list_blobs(bucket, prefix=path)
        return sorted([f'gs://{bucket}/{b.name}' for b in blobs])
    return sorted([os.path.join(dir_name, f) for f in os.listdir(dir_name)])


def dirname(filename):
    match = GCS_RE.match(filename)
    if match:
        return '/'.join(filename.split('/')[:-1])
    return os.path.dirname(filename)


def basename(filename):
    match = GCS_RE.match(filename)
    if match:
        path = match.group('path')
        return path.split('/')[-1]
    return os.path.basename(filename)


def pathjoin(path, *paths):
    match = GCS_RE.match(path)
    if match:
        return '/'.join([path] + list(paths))
    return os.path.join(path, *paths)


def glob(pattern):
    match = GCS_RE.match(pattern)
    if match:
        bucket = match.group('bucket')
        path = match.group('path')
        storage_client = io_lib.get_storage_client()
        blobs = storage_client.list_blobs(bucket, prefix=path)
        return [f'gs://{bucket}/{b.name}' for b in blobs]
    return _glob.glob(pattern)
