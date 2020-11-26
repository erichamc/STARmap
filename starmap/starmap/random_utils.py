"""Utilities to aid in using deterministic randomness in pipeline."""

import hashlib
import json

import numpy as np


def info2seed(block_info):
    """Create a seed from a hash of the json-serialized version of dictionary."""
    # Using JSON comes with its challenges: dtypes cannot be serialized by json
    for key in block_info:
        if isinstance(block_info[key].get('dtype'), np.dtype):
            block_info[key]['dtype'] = block_info[key]['dtype'].name

    # Using JSON comes with its challenges: keys must be strings.
    new_dct = {str(k): v for k, v in block_info.items()}

    encoded = json.dumps(new_dct, sort_keys=True).encode()
    digest = hashlib.md5(encoded).digest()
    return np.frombuffer(digest, dtype=np.uint32)
