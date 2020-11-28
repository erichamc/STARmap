"""Utilities to aid in using deterministic randomness in pipeline."""

import hashlib
import json

import numpy as np


def info2seed(block_info, name):
    """Create a seed from a hash of the json-serialized version of dictionary."""
    if block_info is None:
        return 0

    # Using JSON comes with its challenges: dtypes cannot be serialized by json
    for key in block_info:
        if isinstance(block_info[key].get('dtype'), np.dtype):
            block_info[key]['dtype'] = block_info[key]['dtype'].name
        if isinstance(block_info[key].get('dtype'), type):
            block_info[key]['dtype'] = block_info[key]['dtype'].__qualname__

    # Using JSON comes with its challenges: keys must be strings.
    new_dct = {str(k): v for k, v in block_info.items()}

    block_info_json = json.dumps(new_dct, sort_keys=True)

    md5hash = hashlib.md5()
    md5hash.update(block_info_json.encode())
    md5hash.update(name.encode())

    digest = md5hash.digest()
    return np.frombuffer(digest, dtype=np.uint32)
