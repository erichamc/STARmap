"""Methods for registering dots across multiple rounds and channels."""

import numpy as np
import xarray as xr

# TODO: Determine depth automatically from shift sizes


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def calculate_dot_shifts(data, chn_base, upsample_factor=1, order=3):
    """Calculate shifts for each (round, channel) relative to the base round and channel.

    Two shifts are applied:
        - Intra-channel: Register rounds to initial round
        - Inter-channel: Sums channels within round and registers each channel to `chn_base`

    Parameters
    ----------
    data: xarray.DataArray of shape (rounds, channels, z, y, x)
        Data to register
    chn_base : int
        Channel to register all other channels against
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.
    order : int
        Order of interpolation when shifting data.

    Returns
    -------
    shift_info : array chunked like `data`, carrying data with shape (3, 5):
        3: kinds of shift: intra-channel, inter-channel, and final
        5: shift calculation (3d shift, error, diffphase)
    """
    # Rechunk data so that all rounds and channels for a region are chunked together.
    data = data.chunk({"round": -1, "channel": -1})

    (chn_idx,) = np.where(data["channel"] == chn_base)
    chn_idx = chn_idx.item()

    # Need dask since xarray.map_blocks does not support changing chunks or axes.
    # Verify dimension ordering before dropping out of xarray into dask.
    assert data.dims == ("round", "channel", "z", "y", "x")
    shifts = data.data.map_blocks(
        calculate_dot_shifts_chunk,
        dtype=np.float32,
        chunks=(data.shape[0], data.shape[1], 1, 1, 1, 3, 5),
        new_axis=(5, 6),
        chn_idx=chn_idx,
        upsample_factor=upsample_factor,
        order=order,
    )
    # TODO: Create descriptive coordinates for kind and shift
    coords = [
        ("round", data.coords["round"].data),
        ("channel", data.coords["channel"].data),
    ]
    for idx, dim in enumerate(
        ["z_chunk", "y_chunk", "x_chunk", "shift_kind", "shift"], 2
    ):
        coords.append((dim, range(shifts.shape[idx])))
    return xr.DataArray(shifts, coords=coords, name="shifts")


def calculate_dot_shifts_chunk(chunk, chn_idx, upsample_factor, order):
    """Calculate registration shifts for a single chunk.  See `calculate_shifts` for details."""
    # TODO: equalize?
    if chunk.ndim != 5:
        raise ValueError(
            "Registration works on 5-d chunks (round, channel, z, y, x), but shape given is %s"
            % chunk.shape
        )

    ds_intra, data_shifted = intrachannel_registration(chunk, upsample_factor, order)

    # Remove edges with nan's that were shifted in during intrachannel registration.
    shift_max = ds_intra["shift"].max(dim=["round", "channel"]).values
    shift_min = ds_intra["shift"].min(dim=["round", "channel"]).values

    shift_max = np.ceil(shift_max).astype(np.int64)
    shift_min = np.floor(shift_min).astype(np.int64)
    slice_z = slice(
        shift_max[0], data_shifted.shape[2] + shift_min[0]
    )  # pylint: disable=unsubscriptable-object
    slice_y = slice(
        shift_max[1], data_shifted.shape[3] + shift_min[1]
    )  # pylint: disable=unsubscriptable-object
    slice_x = slice(
        shift_max[2], data_shifted.shape[4] + shift_min[2]
    )  # pylint: disable=unsubscriptable-object
    data_shifted = data_shifted[:, :, slice_z, slice_y, slice_x]
    num_nan = np.count_nonzero(np.isnan(data_shifted))
    if num_nan:
        raise RegistrationError("Algorithm error: Shifted edges has failed.")

    # Max project across rounds.
    ds_inter = interchannel_registration(data_shifted, chn_idx, upsample_factor)

    shift_info = full_reg(ds_intra, ds_inter)

    # Add  the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    return np.expand_dims(shift_info, (2, 3, 4)).astype(
        np.float32
    )  # shape = (nrounds, nchannels, 1, 1, 1, 3, 5)


def intrachannel_registration(data, upsample_factor, order):
    """Register all the rounds to the initial round, calculating each channel independently.

    Parameters
    ----------
    data: numpy.array of shape (rounds, channels, z, y, x)
        Data to be registered
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.
    order : int
        Order of interpolation when shifting data.

    Returns
    -------
    registered: xr.Dataset
        Contains the shifts, error, and phase difference calculated for each round/channel in input data
    data_shifted: array with same shape as `data`
        Data after shifting for intrachannel offsets
    """
    import cupy as cp
    from cupyx.scipy import fft

    num_rounds = data.shape[0]
    num_channels = data.shape[1]
    num_dims = len(data.shape) - 2

    data_vars = {
        "shift": (
            ("round", "channel", "dim"),
            np.zeros((num_rounds, num_channels, num_dims)),
        ),
        "error": (("round", "channel"), np.zeros((num_rounds, num_channels))),
        "diffphase": (("round", "channel"), np.zeros((num_rounds, num_channels))),
    }
    coords = {
        "round": range(num_rounds),
        "channel": range(num_channels),
        "dim": range(num_dims),
    }
    registered = xr.Dataset(data_vars=data_vars, coords=coords)

    data_shifted = np.empty_like(data)

    # Each round-channel slice is added to GPU in each inner loop to avoid consuming too much memory.
    # Perform FFT outside of registration.phase_cross_correlation and use space='fourier', which avoids
    # having to do multiple FFTs on the base slice.
    for chn in range(num_channels):
        data_base = cp.asarray(data[0][chn])
        data_fft_base = fft.fftn(data_base)
        del data_base
        for rnd in range(num_rounds):
            if rnd == 0:
                data_shifted[rnd][chn] = data[rnd][chn]
                shift, error, diffphase = np.zeros(3), np.nan, np.nan
            else:
                data_slice = cp.asarray(data[rnd][chn])
                data_fft = fft.fftn(data_slice)
                from cupyimg.skimage import registration

                shift, error, diffphase = registration.phase_cross_correlation(
                    data_fft_base,
                    data_fft,
                    upsample_factor=upsample_factor,
                    space="fourier",
                )
                del data_fft
                # TODO: Once order>1 is implemented in the official cupyx, switch to it.
                # https://github.com/mritools/cupyimg/issues/6
                # import cupyx.scipy.ndimage.interpolation as interp
                import cupyimg.scipy.ndimage.interpolation as interp

                # TODO: Once nan cval supported, switch to it.
                # https://github.com/cupy/cupy/issues/4082
                data_shifted_cp = interp.shift(data_slice, shift, order=order)
                data_shifted[rnd][chn] = cp.asnumpy(data_shifted_cp)
                del data_shifted_cp
                del data_slice
                shift, error, diffphase = (
                    cp.asnumpy(shift),
                    cp.asnumpy(error),
                    cp.asnumpy(diffphase),
                )
                if error.shape == (
                    1,
                ):  # Upsampling > 1 returns an array of size one instead of scalar.
                    error = error[0]
            loc = {"round": rnd, "channel": chn}
            registered["shift"].loc[
                loc
            ] = shift  # pylint: disable=unsupported-assignment-operation
            registered["error"].loc[
                loc
            ] = error  # pylint: disable=unsupported-assignment-operation
            registered["diffphase"].loc[
                loc
            ] = diffphase  # pylint: disable=unsupported-assignment-operation
        del data_fft_base

    return registered, data_shifted


def interchannel_registration(data_shifted, chn_idx, upsample_factor):
    """Register all channels to `chn_idx`.

    Parameters
    ----------
    data_shifted: array of shape (round, channel, z, y, x)
        Data to register, pre-corrected for round-to-round movement.
    chn_idx: int
        Channel to register all other channels against
    upsample_factor: int
        controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns
    -------
    registered: xr.Dataset
        Contains the shifts, error, and phase difference calculated for each channel in input data
    """
    import cupy as cp
    from cupyx.scipy import fft

    data_shifted = data_shifted.max(axis=0)  # Max project across rounds

    num_channels = data_shifted.shape[0]
    num_dims = len(data_shifted.shape) - 1

    data_vars = {
        "shift": (("channel", "dim"), np.zeros((num_channels, num_dims))),
        "error": (("channel"), np.zeros((num_channels))),
        "diffphase": (("channel"), np.zeros((num_channels))),
    }
    coords = {"channel": range(num_channels), "dim": range(num_dims)}
    registered = xr.Dataset(data_vars=data_vars, coords=coords)

    # Each round-channel slice is added to GPU in each inner loop to avoid consuming too much memory.
    # Perform FFT outside of registration.phase_cross_correlation and use space='fourier', which avoids
    # having to do multiple FFTs on the base slice.
    data_base = cp.asarray(data_shifted[chn_idx])
    data_fft_base = fft.fftn(data_base)
    del data_base
    for chn in range(num_channels):
        if chn == chn_idx:
            shift, error, diffphase = np.zeros(3), np.nan, np.nan
        else:
            data_slice = cp.asarray(data_shifted[chn])
            data_fft = fft.fftn(data_slice)
            del data_slice
            from cupyimg.skimage import registration

            shift, error, diffphase = registration.phase_cross_correlation(
                data_fft_base,
                data_fft,
                upsample_factor=upsample_factor,
                space="fourier",
            )
            del data_fft
            shift, error, diffphase = (
                cp.asnumpy(shift),
                cp.asnumpy(error),
                cp.asnumpy(diffphase),
            )
            if error.shape == (
                1,
            ):  # Upsampling > 1 returns an array of size one instead of scalar.
                error = error[0]

        loc = {"channel": chn}
        registered["shift"].loc[
            loc
        ] = shift  # pylint: disable=unsupported-assignment-operation
        registered["error"].loc[
            loc
        ] = error  # pylint: disable=unsupported-assignment-operation
        registered["diffphase"].loc[
            loc
        ] = diffphase  # pylint: disable=unsupported-assignment-operation
    del data_fft_base
    return registered


def full_reg(ds_intra, ds_inter):
    """Calculate final shifts to initial data array.

    Parameters
    ----------
    dfs_intra: xr.Dataset
        Intra-channel shifts with index (rnd, chn) and columns reg_shift (3d array), error, and diffphase
    df_inter: xr.Dataset
        Inter-channel shifts with index (chn,) and columns reg_shift (3d array), error, and diffphase

    Returns
    -------
    shift_info : array of shape (nrounds, nchannels, 3, 5)
        Data about the shift for all (round, channel) combinations is indexed by dimensinos 5 (size 3) and 6 (size 5):
            5 params: Intra-channel ed shift vector, RMS error, and diffphase
            5 params: Intra-round 3d shift vector, RMS error, and diffphase
            5 params: Total 3d shift vector, NaN, and NaN
    """
    shape = (len(ds_intra["round"]), len(ds_intra["channel"]), 3, 5)
    shift_info = np.full(shape, np.nan, dtype=np.float32)

    shift_info[..., 0, :3] = ds_intra["shift"]
    shift_info[..., 0, 3] = ds_intra["error"]
    shift_info[..., 0, 4] = ds_intra["diffphase"]

    shift_info[..., 1, :3] = ds_inter["shift"]
    shift_info[..., 1, 3] = ds_inter["error"]
    shift_info[..., 1, 4] = ds_inter["diffphase"]

    shift_info[..., 2, :3] = ds_intra["shift"] + ds_inter["shift"]

    return shift_info
