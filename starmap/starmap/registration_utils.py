"""Routines common to standard and dot-based registration."""

import csaps
import numpy as np
import xarray as xr


def nd_shift(img, shift, cval=0):
    """Simple integer pixel shifter."""
    # ndimage sub-pixel registration is super duper slow.
    # return ndimage.shift(img, shift, cval=cval)
    shift = np.round(shift).astype(np.int)
    result = np.roll(img, shift, axis=(0, 1, 2))
    shift_z = shift[0]
    if shift_z > 0:
        result[:shift_z] = cval
    elif shift_z < 0:
        result[shift_z:] = cval

    shift_y = shift[1]
    if shift_y > 0:
        result[:, :shift_y] = cval
    elif shift_y < 0:
        result[:, shift_y:] = cval

    shift_x = shift[2]
    if shift_x > 0:
        result[:, :, :shift_x] = cval
    elif shift_x < 0:
        result[:, :, shift_x:] = cval

    return result


def apply_shift_chunk_vzyx(data, shift):
    """Apply zyx shift to vzyx data, for use within blockwise context."""
    shift = shift.squeeze()
    assert shift.shape == (3, )
    assert data.ndim == 4
    return np.stack([nd_shift(data_rnd, shift, cval=np.nan) for data_rnd in data])


def apply_shift_chunk(data, shift):
    """Apply zyx shift to data, for use within blockwise context."""
    # Arrays are passed in with extra dimensions with length 1.  We remove those dimensions
    # and then add them back at the end.
    orig_shape = data.shape
    data = data.squeeze()
    shift = shift.squeeze()
    result = nd_shift(data, shift, cval=np.nan)
    return result.reshape(orig_shape)


def smooth_shifts(shifts, chunks, smooth_factor):
    if smooth_factor is None:
        shifts_smooth = shifts.copy()
    else:
        shifts_smooth = shifts.chunk(chunks).map_blocks(spline_smooth, kwargs={'smooth_factor': smooth_factor})
        shifts_smooth.attrs = shifts.attrs

    # "None" cannot be serialized within xarray, as it respects the netcdf format.
    shifts_smooth.attrs['smooth'] = smooth_factor if smooth_factor is not None else -1
    if shifts_smooth.name:
        shifts_smooth.name += '_smooth'
    return shifts_smooth


def spline_smooth(chunk, smooth_factor):
    """Spline fit of a 2-d xarray DataArray."""
    # Until templates are allowed in map_blocks, use this hack.
    # https://github.com/pydata/xarray/pull/3816
    if sum(chunk.shape) == 0:
        return chunk

    chunk_np = chunk.data
    orig_shape = chunk_np.shape
    chunk_np = chunk_np.squeeze()
    assert chunk_np.ndim == 3, 'Smoothing implemented only for 2-d (chunks 2 spatial dimensions, plus 1 shift dimension)'

    pnts = [chunk.coords['y_chunk'], chunk.coords['x_chunk']]

    result = []
    for i in range(chunk_np.shape[2]):
        result.append(csaps.csaps(pnts, chunk_np[..., i], pnts, smooth=smooth_factor))

    result = np.stack(result, axis=-1).reshape(orig_shape)
    return xr.DataArray(result, coords=chunk.coords, dims=chunk.dims)
