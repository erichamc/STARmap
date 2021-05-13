"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr

from starmap import utils


class RegistrationError(Exception):
    """Error during registration of data rounds to each other."""


def calculate_shifts(base, data, upsample_factor=1):
    """Calculate per-chunk shifts between base and data.

    Parameters
    ----------
    base: xarray.DataArray of shape (z, y, x)
        Base image for registration.
    data: xarray.DataArray of shape (z, y, x)
        Target image for registration.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shift_info : array chunked like `data`, carrying registration data: (3d shift, error, diffphase)
    """
    # Need dask since xarray.map_blocks does not support changing chunks or axes.
    # Verify dimension ordering before dropping out of xarray into dask.
    assert base.dims == ("z", "y", "x"), "Base dimensions are %s" % str(base.dims)
    assert data.dims == ("z", "y", "x"), "Data dimensions are %s" % str(data.dims)
    assert base.chunks == data.chunks

    # TODO: Use xr.apply_ufunc
    shifts = da.map_blocks(
        calculate_shifts_chunk,
        base.data,
        data.data,
        dtype=np.float32,
        chunks=(1, 1, 1, 5),
        new_axis=3,
        upsample_factor=upsample_factor,
    )
    # TODO: Create descriptive coordinates for shift
    dims = ["z_chunk", "y_chunk", "x_chunk", "shift"]
    coords = {dim: range(shape) for dim, shape in zip(dims, shifts.shape)}
    coords["round"] = data["round"]
    return xr.DataArray(shifts, dims=dims, coords=coords, name="shifts")


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    import cupy as cp
    from cupyimg.skimage import registration

    chunk_base = cp.asarray(chunk_base)
    chunk = cp.asarray(chunk)
    shift, error, diffphase = registration.phase_cross_correlation(
        chunk_base, chunk, upsample_factor=upsample_factor
    )
    shift, error, diffphase = (
        cp.asnumpy(shift),
        cp.asnumpy(error),
        cp.asnumpy(diffphase),
    )
    # Note that error can be either 0-d or size=1 1-d, so we squeeze to always make it 0-d.
    error = error.squeeze()
    result = np.concatenate((shift, [error], [diffphase]))  # shape = (5,)
    # Add the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(result, (0, 1, 2)).astype(np.float32)  # shape = (1, 1, 1, 5)


def combine_shifts(stain, comb, comb_base):
    """Combine the stain and combinatorial shifts for a round.

    All inputs have channel and shift dimensions, along with X_chunk dimensions, where
    X is usually z, y, and/or x.

    Parameters
    ----------
    stain: xr.DataArray
        Shifts for the stains, usually determined from DAPI.
        Non-combinatorial channels need to be populated.
    comb: xr.DataArray
        Combinatorial shifts for all the combinatorial rounds.
        Combinatorial channels should be populated.
    comb_base: xr.DataArray with dims
        Shifts for the stains, for the initial round of the combinatorial rounds.
        Combinatorial channels should be populated.
    """
    # TODO: upstream stages should do these selections.
    comb_channels = comb["channel"]
    stain = stain.drop_sel(channel=comb_channels)
    comb = comb.sel(channel=comb_channels)
    comb_base = comb_base.sel(channel=comb_channels)

    # Exclude extra chunks if any of the rounds was slightly bigger and went over a chunk boundary.
    stain, comb, comb_base = xr.align(
        stain, comb, comb_base, exclude=["channel", "shift"]
    )
    # Now do an "outer" align so they can be merged in the channel dimension.
    stain, comb, comb_base = xr.align(
        stain, comb, comb_base, join="outer", fill_value=0
    )
    return stain + comb + comb_base


def apply_shifts(data, shifts, depth, order):
    """Apply chunked shifts to each channel of the data.

    Parameters
    ----------
    data: xarray.DataArray of shape (channels, z, y, x)
       Needs to have 3-d chunking that matches the z_chunk, y_chunks, x_chunks dimensions of `shifts`
    shifts: nd.array of shape (channels, z_chunks, y_chunks, x_chunks, 3)
    depth : tuple of int of size 3
        Number of pixels each parallel block should share with its neighbors when applying shifts (z, y, x).
    order : int
        Interpolation order

    Returns
    -------
    xarray.DataArray with same shape as `data`
    """
    shifts = shifts.chunk(
        {"channel": 1, "z_chunk": 1, "y_chunk": 1, "x_chunk": 1, "shift": -1}
    )
    data = data.chunk({"channel": 1})

    data_chunks = [len(c) for c in data.chunks]
    shifts_chunks = [len(c) for c in shifts.chunks[:-1]]
    assert data_chunks == shifts_chunks

    depth = (0,) + tuple(depth)

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so the extra dimensions are easily squeezable in the
    #               called function.
    result = utils.blockwise_overlap(
        apply_shift_chunk,
        "czyx",
        data.data,
        "czyx",
        shifts.data,
        "czyxs",
        depth=depth,
        dtype=data.dtype,
        align_arrays=False,
        concatenate=True,
        order=order,
    )
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


def align(data, shifts):
    """Align shifts {dim}_chunk dimensions with data {dim} chunk counts."""
    # Assert dimensions are in a certain order to use integer indexing.
    # TODO: Do this without requiring the dimensions in this order.
    assert shifts.dims == ("channel", "z_chunk", "y_chunk", "x_chunk", "shift")
    assert data.dims == ("channel", "z", "y", "x")

    shifts_size = shifts.shape[1:4]
    if data.chunks is None:
        data_chunks = [(s,) for s in data.shape[1:]]
    else:
        data_chunks = data.chunks[1:]

    shifts_nchunks = [s for s in shifts_size]
    data_nchunks = [len(c) for c in data_chunks]
    nchunks = np.minimum(shifts_nchunks, data_nchunks)
    ncoords = [np.sum(chunks[:num]) for chunks, num in zip(data_chunks, nchunks)]

    shifts_aligned = shifts[:, : nchunks[0], : nchunks[1], : nchunks[2]]
    data_aligned = data[:, : ncoords[0], : ncoords[1], : ncoords[2]]

    return data_aligned, shifts_aligned


def apply_shift_chunk(data, shift, order):
    """Apply czyx shift to czyx data, for use within blockwise context."""
    assert data.ndim == 4
    assert shift.shape == (1, 1, 1, 1, 3)

    if np.count_nonzero(shift) == 0:  # No shift to do.
        return data

    data = data.squeeze(0)  # channel dimension.
    shift = shift.squeeze(
        (0, 1, 2, 3)
    )  # channel, z_chunk, y_chunk, x_chunk dimensions.

    import cupy as cp

    # TODO: Once order>1 is implemented in the official cupyx, switch to it.
    # https://github.com/mritools/cupyimg/issues/6
    # import cupyx.scipy.ndimage.interpolation as interp
    import cupyimg.scipy.ndimage.interpolation as interp

    # TODO: Once nan cval supported, switch to it.
    # https://github.com/cupy/cupy/issues/4082

    data_cp = cp.asarray(data)
    data_shifted_cp = interp.shift(data_cp, shift, order=order)
    data_shifted_cp = data_shifted_cp[None]  # Add back singleton channel dimension.
    return cp.asnumpy(data_shifted_cp)
