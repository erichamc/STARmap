"""Methods for registering dots across multiple rounds and channels."""
import dask.array as da
import numpy as np
import dask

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

def calculate_channel_affines(
    central_fovs,
    dapi_ref_chn,
    comb_ref_chn,
    comb_channels,
    ref_round,
    ref_round_path,
    comb_rounds,
    comb_round_paths,
    resolution,
    fov_len):
    """ Returns a list of transformation dictionaries for given FOVs.
    Used to calculate chromatic corrections for the dataset,
    which should be consistent across FOVs but benefits from averaging.
    """

    transforms = []
    for fov in central_fovs:
        transforms.append(
            dask.delayed(_calculate_channel_affine)(
                comb_round_paths,
                ref_round_path,
                ref_round,
                fov,
                fov_len,
                dapi_ref_chn,
                comb_ref_chn,
                comb_channels,
                comb_rounds,
                resolution
            )
        )
                            
    return transforms

def _compute_rotation_scale_translation(ref, im, upsample_factor=100, resolution=100):
    """ Returns an angle, scale factor, and 2D-shift aligning im to ref.
    Finds transform between two 2D images using phase-cross-correlation.
    Adapted from https://scikit-image.org/docs/stable/auto_examples/registration/plot_register_rotation.html
    """
    
    from skimage.registration import phase_cross_correlation
    from scipy import ndimage
    from scipy import fft
    from skimage import transform
    from skimage.filters import difference_of_gaussians
    from skimage.filters import window
    
    #import cupy as cp
    #from cucim.skimage.registration import phase_cross_correlation
    #from cucim.skimage.filters import difference_of_gaussians
    #from cucim.skimage.filters import window
    #from cupyx.scipy import fft
    #from cucim.skimage import transform
    #from cupyx.scipy import ndimage

    # units are in nm
    low_s, high_s = np.max([200//resolution, 1]), 500//resolution
    wim = difference_of_gaussians(im,low_s,high_s)*window(window_type='hann', shape=im.shape)
    wref = difference_of_gaussians(ref,low_s,high_s)*window(window_type='hann', shape=ref.shape)
    image_fs = np.abs(fft.fftshift(fft.fft2(wref)))
    rts_fs = np.abs(fft.fftshift(fft.fft2(wim)))
    shape = image_fs.shape
    radius = shape[0]//2 # can divide further for lower frequencies
    warped_image_fs = transform.warp_polar(image_fs, radius=radius, output_shape=shape,
                                 scaling='log', order=0)
    warped_rts_fs = transform.warp_polar(rts_fs, radius=radius, output_shape=shape,
                               scaling='log', order=0)

    warped_image_fs = warped_image_fs[:shape[0] // 2, :] 
    warped_rts_fs = warped_rts_fs[:shape[0] // 2, :] 

    shifts, _, _ = phase_cross_correlation(
        warped_image_fs,
        warped_rts_fs,
        upsample_factor=upsample_factor,
        normalization=None)
    # Use translation parameters to calculate rotation and scaling parameters
    shiftr, shiftc = shifts[:2]
    recovered_angle = (360 / shape[0]) * shiftr
    klog = shape[1] / np.log(radius)
    shift_scale = np.exp(shiftc / klog)
    corrected_im = transform.rescale(ndimage.rotate(im, np.array(-recovered_angle), reshape=False), float(1/shift_scale))
    yfill = (ref.shape[0]-corrected_im.shape[0])/2
    xfill = (ref.shape[1]-corrected_im.shape[1])/2
    pad_array = [[np.max([0,np.floor(yfill).astype('int')]),np.max([0,np.ceil(yfill).astype('int')])],
                 [np.max([0,np.floor(xfill).astype('int')]),np.max([0,np.ceil(xfill).astype('int')])]]
    if (yfill>0) or (xfill>0):
        corrected_im = np.pad(corrected_im, pad_array)
    if (yfill<0):
        corrected_im = corrected_im[np.floor(np.abs(yfill)).astype('int'):-np.ceil(np.abs(yfill)).astype('int'), :][:ref.shape[0],:]
    if (xfill<0):
        corrected_im = corrected_im[:, np.floor(np.abs(xfill)).astype('int'):-np.ceil(np.abs(xfill)).astype('int')][:,:ref.shape[1]]

    upsample_min = np.min([upsample_factor, 10.])

    shifts_tr, _, _ = phase_cross_correlation(ref*window(window_type='hann', shape=ref.shape),
                                              corrected_im*window(window_type='hann', shape=im.shape),
                                              upsample_factor=upsample_min,
                                              normalization=None)
    return [recovered_angle, shift_scale, shifts_tr]

def _calculate_channel_affine(
    comb_round_paths,
    ref_round_path,
    ref_round,
    fov,
    fov_len,
    dapi_ref_chn,
    comb_ref_chn,
    comb_channels,
    comb_rounds,
    resolution,
    upsample_factor=100):

    from skimage.registration import phase_cross_correlation
    from scipy import ndimage
    from scipy import fft
    from skimage import transform
    from skimage.filters import difference_of_gaussians
    from skimage.filters import window

    #import cupy as cp
    #from cucim.skimage.registration import phase_cross_correlation
    #from cupyx.scipy import ndimage
    #from cupyx.scipy import fft
    #from cucim.skimage import transform
    #from cucim.skimage.filters import difference_of_gaussians
    #from cucim.skimage.filters import window
    from starmap.utils import os_lib
    from starmap.utils import io_lib

    paths = [p for i,p in enumerate(comb_round_paths) if comb_rounds[i]!=ref_round]
    dapi_files = [os_lib.glob(os_lib.join(path,f'CH_{dapi_ref_chn}',f'F{fov.zfill(fov_len)}.tif'))[0] for path in paths]
    ref_dapi_path = os_lib.glob(os_lib.join(ref_round_path,f'CH_{dapi_ref_chn}',f'F{fov.zfill(fov_len)}.tif'))[0]
    ref_im = np.array(io_lib.read_tiff(ref_dapi_path).max(0)).astype(np.float32)

    # find max-proj round-by-round shifts
    shifts = []
    upsample_min = np.min([upsample_factor, 10])
    for dapi_fn in dapi_files:
        dapi_im = np.array(io_lib.read_tiff(dapi_fn).max(0).astype(np.float32))
        shift,_,_ = phase_cross_correlation(ref_im,
                                            dapi_im,
                                            upsample_factor=upsample_min,
                                            normalization=None)
        shifts.append(shift)
    shifted_rounds = [r for r in comb_rounds if r!=ref_round]
    shift_dict = dict(zip(shifted_rounds, shifts)) # first round is the ref
    
    transforms = {}
    
    combinatorial_reference = np.zeros(ref_im.shape)
    # build combinatorial reference channel (max stack across rounds for one channel)
    for i, r in enumerate(comb_rounds):
        path = comb_round_paths[i]
        im = np.array(io_lib.read_tiff(os_lib.glob(os_lib.join(path,f'CH_{comb_ref_chn}',f'F{fov.zfill(fov_len)}.tif'))[0]).max(0).astype(np.float32))
        if r != ref_round:
            im = ndimage.shift(im, shift_dict[r])
        combinatorial_reference = np.max(np.stack([combinatorial_reference, im]),0)
    
    # max project each channel across combinatorial rounds and then align it to the reference channel round-max
    channels = [c for c in comb_channels if c!=comb_ref_chn]
    for ch in channels:
        channel_max_im = np.zeros(ref_im.shape)
        for i, r in enumerate(comb_rounds):
            path = comb_round_paths[i]
            im = np.array(io_lib.read_tiff(os_lib.glob(os_lib.join(path,f'CH_{ch}',f'F{fov.zfill(fov_len)}.tif'))[0]).max(0).astype(np.float32))
            if r != ref_round:
                im = ndimage.shift(im, shift_dict[r])
            channel_max_im = np.max(np.stack([channel_max_im, im]),0)
        
        transforms[ch] = _compute_rotation_scale_translation(combinatorial_reference, channel_max_im, upsample_factor=upsample_factor, resolution=resolution)

    # set a passthrough transformation for reference channel    
    transforms[comb_ref_chn] = [0., 1., np.zeros(2)]

    return transforms