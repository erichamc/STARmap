"""Module for registering a group of rounds to another image based on a single channel."""

import dask.array as da
import numpy as np
import xarray as xr

from starmap import registration_utils
from starmap import utils


class RegistrationError(Exception):
    """Error during registration of data rounds to each other."""


def register_round(data,
                   data_base,
                   stain_base,
                   depth,
                   smooth_factor=None,
                   upsample_factor=1,
                   register_interpolation_order=1):
    """Shift full DataArray uniformly across channels, based on registration of single channel to base image.
    See `calculate_shifts` and `apply_shifts` for details about registration.
    Parameters
    ----------
    data : xarray.DataArray of shape (channel, z, y, x)
        Data array to be registered.  All channels are shifted uniformly.
    data_base : xarray.DataArray of shape (z, y, x)
        Data to register other data against.
    stain_base : str
        Name of the stain to use for registering rounds
    depth : tuple of int of size 3
        Number of pixels each parallel block should share with its neighbors when applying shifts (z, y, x).
    smooth_factor: float (between 0 and 1)
        Smoothing parameter for spline fit of spatial distribution of tile shift offsets.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.
    register_interpolation_order : int
        Interpolation order when applying shifts.
    Returns
    -------
    registration_info : tuple of size 3
        data_reg : xarray.DataArray with same shape as `data`
        shifts_orig: array - see `calculate_shifts` for details on its contents
        shifts_smooth: array - shifts_orig after smoothing spatially across dataset
    """
    if depth[0] != 0:
        raise ValueError('Registration not configured for using non-zero z-depth: %s' % str(depth))
    # TODO: Setup registration to work with z-chunks, too.
    data = data.chunk({'z': -1})

    # Work around a problem when the minimum chunk size (usually the last chunk along a dimension)
    # is smaller than the requested depth.
    orig_chunks = data.chunks
    data = utils.rechunk_for_depth(data, {'z': depth[0], 'y': depth[1], 'x': depth[2]})
    data_base = utils.rechunk_for_depth(data_base, {'z': depth[0], 'y': depth[1], 'x': depth[2]})

    encoding = data['encoding'].where(data['encoding'] == stain_base, drop=True)
    channel_base = encoding['channel'].item()
    data_stain = data.sel(channel=channel_base)

    shifts_orig = calculate_shifts(data_base, data_stain, upsample_factor)

    # TODO: Setup smoothing to work with z-chunks, too.
    smoothing_chunks = {'z_chunk': 1, 'y_chunk': -1, 'x_chunk': -1, 'shift': -1}
    shifts_smoothed = registration_utils.smooth_shifts(shifts_orig, smoothing_chunks, smooth_factor)

    shifts = shifts_smoothed.sel(shift=[0, 1, 2])  # Select out the 3-d shift values (ignore error + phase terms)
    shifts = xr.concat([shifts for _ in range(len(data['channel']))], dim='channel')
    data_registered = apply_shifts(data, shifts, depth, register_interpolation_order)
    data_registered = data_registered.chunk(orig_chunks)

    data_registered = data_registered.chunk({'channel': 1})
    shifts_orig = shifts_orig.chunk(-1)
    shifts_smoothed = shifts_smoothed.chunk(-1)

    results = data_registered, shifts_orig, shifts_smoothed

    processing = {
        'name': 'register',
        'round_base': data_base['round'].item(),
        'stain_base': stain_base,
        'depth': depth,
        'shift_smooth': smooth_factor,
        'upsample_factor': upsample_factor
    }

    for result in results:
        if 'processing' not in result.attrs:
            result.attrs['processing'] = []
        result.attrs['processing'].append(processing)
    return results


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
    assert base.dims == ('z', 'y', 'x'), 'Base dimensions are %s' % str(base.dims)
    assert data.dims == ('z', 'y', 'x'), 'Data dimensions are %s' % str(data.dims)
    assert base.chunks == data.chunks

    # TODO: Use xr.apply_ufunc
    shifts = da.map_blocks(calculate_shifts_chunk,
                           base.data,
                           data.data,
                           dtype=np.float32,
                           chunks=(1, 1, 1, 5),
                           new_axis=3,
                           upsample_factor=upsample_factor)
    # TODO: Create descriptive coordinates for shift
    dims = ['z_chunk', 'y_chunk', 'x_chunk', 'shift']
    coords = {dim: range(shape) for dim, shape in zip(dims, shifts.shape)}
    coords['round'] = data['round']
    return xr.DataArray(shifts, dims=dims, coords=coords, name='shifts')


def calculate_shifts_chunk(chunk_base, chunk, upsample_factor=1):
    """Calculate 5 shift parameters (3d shift, error, diffphase), expaned to shape amenable to 3-d chunking."""
    # pylint: disable=import-outside-toplevel
    import cupy as cp
    from cupyimg.skimage import registration
    chunk_base = cp.asarray(chunk_base)
    chunk = cp.asarray(chunk)
    shift, error, diffphase = registration.phase_cross_correlation(chunk_base, chunk, upsample_factor=upsample_factor)
    shift, error, diffphase = cp.asnumpy(shift), cp.asnumpy(error), cp.asnumpy(diffphase)
    # Note that error can be either 0-d or size=1 1-d, so we squeeze to always make it 0-d.
    error = error.squeeze()
    result = np.concatenate((shift, [error], [diffphase]))  # shape = (5,)
    # Add the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(result, (0, 1, 2)).astype(np.float32)  # shape = (1, 1, 1, 5)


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
    data = data.chunk({'channel': 1})
    shifts = shifts.chunk({'channel': 1, 'z_chunk': 1, 'y_chunk': 1, 'x_chunk': 1, 'shift': -1})

    assert tuple(len(c) for c in data.chunks) == tuple(len(c) for c in shifts.chunks[:-1])

    depth = (0, ) + tuple(depth)

    # Note the use of .data to get underlying dask arrays.  There is limited xarray support
    # for overlapping computations, so dask is used instead.
    # Notes about parameters used here:
    #  align_arrays: False because `data` and `shifts` have different sizes (data has zyx data, while shifts has the
    #                shift vectors) but are chunked the same.  If this is True, it is assumed both arrays have the
    #                same shape.
    #  concatenate: Instead of using lists for broadcasted dimensions, just concatenate them into ndarrrays.  In this
    #               case, all lists are size 1 (no repeats), so the extra dimensions are easily squeezable in the
    #               called function.
    result = utils.blockwise_overlap(apply_shift_chunk,
                                     'czyx',
                                     data.data,
                                     'czyx',
                                     shifts.data,
                                     'czyxs',
                                     depth=depth,
                                     dtype=data.dtype,
                                     align_arrays=False,
                                     concatenate=True,
                                     order=order)
    return xr.DataArray(result, coords=data.coords, name=data.name, attrs=data.attrs)


def apply_shift_chunk(data, shift, order):
    """Apply czyx shift to czyx data, for use within blockwise context."""
    assert data.ndim == 4
    assert shift.shape == (1, 1, 1, 1, 3)

    if np.count_nonzero(shift) == 0:  # No shift to do.
        return data

    data = data.squeeze(0)  # channel dimension.
    shift = shift.squeeze((0, 1, 2, 3))  # channel, z_chunk, y_chunk, x_chunk dimensions.

    # pylint: disable=import-outside-toplevel
    import cupy as cp
    # TODO: Once order>1 is implemented in the official cupyx, switch to it.
    # https://github.com/mritools/cupyimg/issues/6
    # import cupyx.scipy.ndimage.interpolation as interp
    import cupyimg.scipy.ndimage.interpolation as interp
    # TODO: Once nan cval supported, switch to it.
    # https://github.com/cupy/cupy/issues/4082

    data_cp = cp.asarray(data)
    data_shifted_cp = interp.shift(data_cp, shift, order=order, mode='nearest')
    data_shifted_cp = data_shifted_cp[None]  # Add back singleton channel dimension.
    return cp.asnumpy(data_shifted_cp)
