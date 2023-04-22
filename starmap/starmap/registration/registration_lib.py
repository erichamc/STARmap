"""Module for registering a group of rounds to another image based on a single channel."""
import dask.array as da
import dask
import numpy as np
from starmap.utils import utils_lib
from starmap.utils import os_lib
from starmap.utils import io_lib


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

    if cp.cuda.is_available():
        from cupyx.scipy import ndimage

        data_cp = cp.asarray(data)
        data_cp[:] = ndimage.shift(data_cp, shift)
        return cp.asnumpy(data_cp)[None]  # Add back singleton channel dimension.
    else:
        from scipy import ndimage
        data[:] = ndimage.shift(data, shift)
        return data_cp[None]  # Add back singleton channel dimension.



def calculate_orthoreg(fovs, ref_round, ref_path, ref_chn, rounds, paths, fov_len, max_shift):
    """ Calculates ZYX rigid translation alignment of fields of view by round to
    a reference round.
    """
    
    fov_round_shifts = []
    for fov in fovs:
        fov_round_shifts.append(
            dask.delayed(_calculate_orthoreg)(
                fov,
                ref_round,
                ref_path,
                ref_chn,
                rounds,
                paths,
                fov_len,
                max_shift
            )
        )
    
    return fov_round_shifts

def _calculate_orthoreg(fov, ref_round, ref_path, ref_chn, rounds, paths, fov_len, max_shift=200.):
    """ Calculates ZYX rigid translation alignment of one FOV by round to
    a reference round. Includes data loading.
    """

    align_rounds = [r for r in rounds if r != ref_round]
    align_paths = [p for p in paths if p != ref_path]

    dapi_ref = os_lib.glob(os_lib.join(ref_path, f'CH_{ref_chn}', f'F{fov.zfill(fov_len)}.tif'))[0]
    img = io_lib.read_tiff(dapi_ref)
    # (yx, zx, zy) projections
    ref_projections = [img.max(dim).astype(np.float32) for dim in range(3)]
    del img

    shifts = []
    for i,r in enumerate(align_rounds):
        fov_round_fn = os_lib.glob(os_lib.join(align_paths[i], f'CH_{ref_chn}', f'F{fov.zfill(fov_len)}.tif'))[0]
        img = io_lib.read_tiff(fov_round_fn)
        shifts.append(find_projection_shifts(ref_projections, img, upsample_factor=10, max_shift=max_shift))
        del img
    
    fov_shifts = dict(zip(align_rounds, shifts))
    fov_shifts[ref_round] = np.zeros(3) # reference round has zero shifts
    return fov_shifts

def find_projection_shifts(ref_projections, img, upsample_factor=10, max_shift=120.):

    from skimage.registration import phase_cross_correlation as cpu_pcc

    #ref_xy_proj, ref_zx_proj, ref_zy_proj = projections
    projections = [img.max(dim).astype(np.float32) for dim in range(3)]
    ortho_shifts = [cpu_pcc(
                    ref_projections[dim],
                    projections[dim],
                    upsample_factor=upsample_factor,
                    normalization=None)[0] for dim in range(3)]

    # combine shifts and average (2 estimates per dimension)
    shifts = np.zeros(3)
    shifts[1:] += ortho_shifts[0]
    shifts[[0,2]] += ortho_shifts[1]
    shifts[[0,1]] += ortho_shifts[2]
    shifts /= 2.
    if np.any(np.abs(shifts)>max_shift):
        shifts = np.zeros(3)
    
    return shifts