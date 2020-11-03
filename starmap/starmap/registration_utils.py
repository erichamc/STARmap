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
        shifts_smooth_da = shifts.chunk(chunks).data.map_blocks(spline_smooth,
                                                                dtype=shifts.dtype,
                                                                smooth_factor=smooth_factor)
        shifts_smooth = xr.DataArray(shifts_smooth_da,
                                     dims=shifts.dims,
                                     coords=shifts.coords,
                                     attrs=shifts.attrs,
                                     name=shifts.name)

    # "None" cannot be serialized within xarray, as it respects the netcdf format.
    shifts_smooth.attrs['smooth'] = smooth_factor if smooth_factor is not None else -1
    if shifts_smooth.name:
        shifts_smooth.name += '_smooth'
    return shifts_smooth


def spline_smooth(chunk, smooth_factor):
    """Spline fit of a 2-d xarray DataArray."""
    if sum(chunk.shape) == 0:
        return chunk

    orig_shape = chunk.shape

    chunk = chunk.squeeze()
    pnts = [list(range(chunk.shape[0])), list(range(chunk.shape[1]))]

    result = []
    for i in range(chunk.shape[2]):
        result.append(csaps.csaps(pnts, chunk[..., i], pnts, smooth=smooth_factor))

    return np.stack(result, axis=-1).reshape(orig_shape)


# TODO: Is there a easier-to-read way to accomplish this?
def combine_shifts(shifts_stain, shifts_comb, shifts_comb_base):
    """Combine the stain and combinatorial shifts for a round with both types of shifts.

    All arrays are expected to be for one `round` and have a leading `channel` dimension.

    Parameters
    ----------
    shifts_stain: xr.DataArray with dims
        Shifts for the stains, usually determined from DAPI.  All channels should be populated.
    shifts_comb: xr.DataArray
        Combinatorial shifts for all the combinatorial rounds.  Only combinatorial channels should be populated.
    shifts_comb_base: xr.DataArray with dims
        Shifts for the stains, for the initial round of the combinatorial rounds.  All channels should be populated.
    """
    # Dask does not allow in-place update, so need to break out comb/non-comb channels, and then concat.
    comb_channels = shifts_comb['channel']
    shifts_comb_channels = shifts_comb + shifts_comb_base.sel(channel=comb_channels)
    shifts_stain_channels = shifts_stain.drop_sel(channel=comb_channels)

    # Need to re-sort by channel, as concat does not sort.
    shifts = xr.concat([shifts_comb_channels, shifts_stain_channels], 'channel')
    return shifts.loc[{'channel': sorted(shifts.coords['channel'].values)}]
