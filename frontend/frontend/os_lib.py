"""Common I/O lib to abstract away underlying filesystem."""
# TODO: Combine this into a common io_lib for entire projectt

import os
import re

from starmap.common import io_lib


GCS_RE = re.compile(r'^gs://(?P<bucket>\S+?)/(?P<path>\S+)$')

def listdir(dirname):
    match = GCS_RE.match(dirname)
    if match:
        bucket = match.group('bucket')
        path = match.group('path')
        storage_client = io_lib.get_storage_client()
        blobs = storage_client.list_blobs(bucket, prefix=path)
        return [f'gs://{bucket}/{b.name}' for b in blobs]
    return [os.path.join(dirname, f) for f in os.listdir(dirname)]
