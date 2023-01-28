"""Stitching library."""

from starmap import storage
from starmap.storage import raw_data

from . import terastitch

import numpy as np
from xml.etree import ElementTree




def stitch_round(
    tiff_path,
    shape,
    num_channels,
    dtype,
    fov_len,
    processed_path,
    algorithm,
    chunks,
    **kwargs
):
    if not (isinstance(chunks, tuple) and len(chunks) == 3):
        raise ValueError("chunks must be a tuple of length 3")

    # There are 3 different algorithms that use different parameters
    # The convention used here is that a 'None' argument implies that use of the default,
    # so it is safe to remove keys with values of 'None'.
    keys_del = [key for key in kwargs if kwargs[key] is None]
    for key in keys_del:
        del kwargs[key]

    if algorithm == "adjacent":
        return stitch_adjacent_round(
            tiff_path,
            shape,
            num_channels,
            dtype,
            fov_len,
            processed_path,
            chunks,
            **kwargs
        )
    if algorithm == "terastitch":
        return terastitch.terastitch_round(
            tiff_path, dtype, processed_path, chunks, **kwargs
        )
    raise ValueError("Unknown stitch algorithm: %s" % algorithm)


def stitch_adjacent_round(
    tiff_path,
    shape,
    num_channels,
    dtype,
    fov_len,
    processed_path,
    chunks,
    layout=None,
    trim=None,
    overwrite=False,
    **kwargs
):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    if trim is not None:
        if not (isinstance(trim, tuple) and len(trim) == 3):
            raise ValueError("If specified, trim must be a tuple of length 3")
        trim = tuple(
            slice(*val) if isinstance(val, tuple) else slice(val) for val in trim
        )

    arr = raw_data.read_round_adjacent_tiff(
        tiff_path,
        shape,
        num_channels,
        dtype,
        fov_len,
        chunks,
        layout,
        trim,
    )
    return storage.write_array(arr, processed_path, overwrite=overwrite)

