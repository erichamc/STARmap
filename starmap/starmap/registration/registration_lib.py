"""Module for registering a group of rounds to another image based on a single channel."""
import dask.array as da
import numpy as np
from starmap.utils import utils_lib


def calculate_shifts(base, data, upsample_factor=1):
    """Calculate per-chunk shifts between base and data.

    Parameters
    ----------
    base: array with dims: z, y, x
        Base image for registration.
    data: array with dims: z, y, x
        Target image for registration.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shift_info : array chunked like `data`, carrying registration data: (3d shift, error, diffphase)
    """
    assert base.ndim == 3
    assert data.ndim == 3
    base = da.asarray(base)
    data = da.asarray(data)
    assert base.chunks == data.chunks

    return da.map_blocks(
        calculate_shifts_chunk,
        base,
        data,
        dtype=np.float32,
        chunks=(1, 1, 1, 3),
        new_axis=3,
        upsample_factor=upsample_factor,
    )


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1, trim_frac=0.1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    import cupy as cp
    from cucim.skimage import registration

    # Trim off a small percentage of both chunks around the edges.
    def trim(val):
        delta = int(trim_frac * val)
        return slice(delta, -delta)

    slices = tuple(trim(s) for s in chunk.shape)
    chunk_base = cp.asarray(chunk_base[slices])
    chunk = cp.asarray(chunk[slices])

    shift, _, _ = registration.phase_cross_correlation(
        chunk_base, chunk, upsample_factor=upsample_factor
    )
    shift = cp.asnumpy(shift)
    # Add the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(shift, (0, 1, 2)).astype(np.float32)  # shape = (1, 1, 1, 3)

def apply_shifts(data, shifts, depth):
    """Apply chunked shifts to each channel of the data.
    Parameters
    ----------
    data: array with dims: channels, z, y, x
       Needs to have 3-d chunking that matches the z_chunk, y_chunks, x_chunks dimensions of `shifts`
    shifts: nd.array of shape (channels, z_chunks, y_chunks, x_chunks, 3)
    depth : tuple of int of size 3
        Number of pixels each parallel block should share with its neighbors when applying shifts (z, y, x).
    Returns
    -------
    array with same shape as `data`
    """
    data = da.asarray(data).rechunk({0: 1})
    shifts = da.asarray(shifts).rechunk((1, 1, 1, 1, -1))

    data_chunks = [len(c) for c in data.chunks]
    shifts_chunks = [len(c) for c in shifts.chunks[:-1]]
    assert data_chunks == shifts_chunks

    depth = (0,) + tuple(depth)

    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so the extra dimensions are easily squeezable in the
    #               called function.
    return utils_lib.blockwise_overlap(
        apply_shift_chunk,
        "czyx",
        data,
        "czyx",
        shifts,
        "czyxs",
        depth=depth,
        dtype=data.dtype,
        boundary="reflect",
        align_arrays=False,
        concatenate=True,
    )

def apply_shift_chunk(data, shift):
    """Apply czyx shift to czyx data, for use within blockwise context."""
    assert data.ndim == 4
    assert shift.shape == (1, 1, 1, 1, 3)

    if np.count_nonzero(shift) == 0:  # No shift to do.
        return data

    data = data.squeeze(0)  # channel dimension.
    shift = shift.squeeze((0, 1, 2, 3))  # channel, z_chunk, y_chunk, x_chunk

    import cupy as cp
    from cupyx.scipy import ndimage

    data_cp = cp.asarray(data)
    data_cp[:] = ndimage.shift(data_cp, shift)
    return cp.asnumpy(data_cp)[None]  # Add back singleton channel dimension.