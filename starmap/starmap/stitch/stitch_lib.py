"""Stitching library."""

from starmap import storage
from starmap.storage import raw_data

from . import terastitch


def stitch_round(
    tiff_path,
    resolution,
    shape,
    num_channels,
    dtype,
    fov_len,
    rnd,
    coords,
    processed_path,
    algorithm,
    chunks,
    min_chunk_um=20,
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
            resolution,
            shape,
            num_channels,
            dtype,
            fov_len,
            rnd,
            coords,
            processed_path,
            chunks,
            min_chunk_um,
            **kwargs
        )
    if algorithm == "terastitch":
        stitch_channel = kwargs["stitch_channel"]
        if isinstance(stitch_channel, dict):
            kwargs["stitch_channel"] = stitch_channel[str(rnd)]
        return terastitch.terastitch_round(
            tiff_path,
            resolution,
            dtype,
            rnd,
            coords,
            processed_path,
            chunks,
            min_chunk_um,
            **kwargs
        )
    raise ValueError("Unknown stitch algorithm: %s" % algorithm)


def stitch_adjacent_round(
    tiff_path,
    resolution,
    shape,
    num_channels,
    dtype,
    fov_len,
    rnd,
    coords,
    processed_path,
    chunks,
    min_chunk_um,
    layout=None,
    trim=None,
    overwrite=False,
    **kwargs
):
    """Create dataset by abutting image tiles directly next to each other (no stitching)."""
    if trim:
        if not (isinstance(trim, tuple) and len(trim) == 3):
            raise ValueError("If specified, trim must be a tuple of length 3")
        trim = {"z": trim[0], "y": trim[1], "x": trim[2]}

    arr = raw_data.read_round_adjacent_tiff(
        tiff_path,
        resolution,
        shape,
        num_channels,
        dtype,
        fov_len,
        rnd,
        coords,
        chunks,
        min_chunk_um,
        layout,
        trim,
    )
    arr.attrs["processing"] = [
        {
            "name": "stitch",
            "algorithm": "adjacent",
            "layout": layout,
            "trim": trim,
        }
    ]
    return storage.write_array(arr, processed_path, overwrite=overwrite)
