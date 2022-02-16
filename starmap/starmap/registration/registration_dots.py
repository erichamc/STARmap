"""Methods for registering dots across multiple rounds and channels."""
import dask.array as da
import numpy as np

# TODO: Determine depth automatically from shift sizes


class RegistrationError(Exception):
    """Error occurred during StarMap registration procedure."""


def calculate_dot_shifts(data, chn_idx, upsample_factor=1):
    """Calculate shifts for each (round, channel) relative to the base round and channel.

    Two shifts are applied:
        - Intra-channel: Register rounds to initial round
        - Inter-channel: Sums channels within round and registers each channel to `chn_idx`

    Parameters
    ----------
    data: array with dims: round, channel, z, y, x
        Data to register
    chn_idx : int
        Channel to register all other channels against
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shifts: array with dims: round, channel, z_chunk, y_chunk, x_chunk, z, y, x
    """
    assert data.ndim == 5
    data = da.asarray(data)

    # Rechunk data so that all rounds and channels for a block are chunked together.
    data = data.rechunk({0: -1, 1: -1})

    return data.map_blocks(
        calculate_dot_shifts_chunk,
        dtype=np.float64,
        chunks=(data.shape[0], data.shape[1], 1, 1, 1, 3),
        new_axis=5,
        chn_idx=chn_idx,
        upsample_factor=upsample_factor,
    )


def calculate_dot_shifts_chunk(chunk, chn_idx, upsample_factor=1):
    """Calculate registration shifts for a single chunk.  See `calculate_shifts` for details."""
    shifts_intra, data_shift = intrachannel_reg(chunk, upsample_factor)
    shifts_inter = interchannel_reg(data_shift.max(0), chn_idx, upsample_factor)

    # Broadcast shifts_inter across all rounds.
    shift_info = shifts_intra + shifts_inter[None]

    # Add  the z_chunk, y_chunk, x_chunk dimensions -- used to concat the chunks during map_blocks.
    # shape = (nrounds, nchannels, 1, 1, 1, 3)
    return np.expand_dims(shift_info, (2, 3, 4))


def intrachannel_reg(data, upsample_factor):
    """Register all the rounds to the initial round, calculating each channel independently.

    Parameters
    ----------
    data: numpy.array of shape (rounds, channels, z, y, x)
        Data to be registered
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    Returns
    -------
    shifts: array
        Contains the shifts for each round/channel in input data
    data_shifted: array with same shape as `data`
        Data after shifting for intrachannel offsets
    """
    import cupy as cp
    from cupyx.scipy import fft

    num_rounds = data.shape[0]
    num_channels = data.shape[1]
    num_dims = len(data.shape) - 2

    shifts = np.zeros((num_rounds, num_channels, num_dims))

    data_shifted = np.empty_like(data)

    # Each round-channel slice is added to GPU in each inner loop to avoid consuming too much memory.
    # Perform FFT outside of registration.phase_cross_correlation and use space='fourier', which avoids
    # having to do multiple FFTs on the base slice.
    data_fft_base = cp.empty(data.shape[2:], dtype=cp.complex128)
    data_slice = cp.empty(data.shape[2:], dtype=data.dtype)
    data_fft = cp.empty(data.shape[2:], dtype=cp.complex128)

    for chn in range(num_channels):
        data_fft_base[:] = fft.fftn(cp.asarray(data[0, chn]))
        for rnd in range(num_rounds):
            if rnd == 0:
                data_shifted[rnd, chn] = data[rnd, chn]
                shift = np.zeros(3)
            else:
                data_slice[:] = cp.asarray(data[rnd, chn])
                data_fft[:] = fft.fftn(data_slice)
                from cucim.skimage import registration

                shift, _, _ = registration.phase_cross_correlation(
                    data_fft_base,
                    data_fft,
                    upsample_factor=upsample_factor,
                    space="fourier",
                )
                from cupyx.scipy import ndimage

                data_slice[:] = ndimage.shift(data_slice, shift)
                data_shifted[rnd, chn] = cp.asnumpy(data_slice)
                shift = cp.asnumpy(shift)
            shifts[rnd, chn] = shift

    # Trim edges to remove zeros shifted in during intrachannel registration.
    shift_max = shifts.max(axis=(0, 1))
    shift_min = shifts.min(axis=(0, 1))

    shift_max = np.ceil(shift_max).astype(np.int64)
    shift_min = np.floor(shift_min).astype(np.int64)

    slice_z = slice(shift_max[0], data_shifted.shape[2] + shift_min[0])
    slice_y = slice(shift_max[1], data_shifted.shape[3] + shift_min[1])
    slice_x = slice(shift_max[2], data_shifted.shape[4] + shift_min[2])

    data_shifted = data_shifted[:, :, slice_z, slice_y, slice_x]

    return shifts, data_shifted


def interchannel_reg(data_shifted, chn_idx, upsample_factor):
    """Register all channels to `chn_idx`.

    Parameters
    ----------
    data_shifted: array with dims: channel, z, y, x
        Data to register, pre-corrected for round-to-round movement.
    chn_idx: int
        Channel to register all other channels against
    upsample_factor: int
        controls registration precision (i.e. upsample_factor=10 registers to 0.1 pixels)

    Returns
    -------
    shifts: array
        Contains the shifts calculated for each channel in input data
    """
    import cupy as cp
    from cupyx.scipy import fft

    num_channels = data_shifted.shape[0]
    num_dims = len(data_shifted.shape) - 1

    shifts = np.zeros((num_channels, num_dims))

    # Each round-channel slice is added to GPU in each inner loop to avoid consuming too much memory.
    # Perform FFT outside of registration.phase_cross_correlation and use space='fourier', which avoids
    # having to do multiple FFTs on the base slice.

    # Avoid running on empty slices
    if data_shifted[chn_idx].size:
        data_base = cp.asarray(data_shifted[chn_idx])
        data_fft_base = fft.fftn(data_base)
        del data_base
        for chn in range(num_channels):
            if chn == chn_idx:
                continue
            data_slice = cp.asarray(data_shifted[chn])
            data_fft = fft.fftn(data_slice)
            del data_slice
            from cucim.skimage import registration

            shift, _, _ = registration.phase_cross_correlation(
                data_fft_base,
                data_fft,
                upsample_factor=upsample_factor,
                space="fourier",
            )
            del data_fft
            shifts[chn] = cp.asnumpy(shift)
        del data_fft_base
    return shifts
