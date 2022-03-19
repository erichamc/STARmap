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
    data = da.asarray(data)
    result = []
    for chn in range(shifts.shape[0]):
        tform = create_transform(shifts[chn], data[chn].chunks)
        result_chn = data[chn].map_overlap(
            transform_chunk,
            tform=tform,
            orig_depth=depth,
            depth=depth,
            boundary="nearest",
            meta=np.array((), data.dtype),
        )
        result.append(result_chn)
    return da.stack(result)

def create_transform(shifts, chunks):
    from scipy import interpolate
    shifts = np.moveaxis(shifts, -1, 0)

    ndim = len(chunks)
    shape = [sum(c) for c in chunks]

    # Gets the coordinates of every chunk's center, which can be used to
    # define a transform interior to the points.
    coords = []
    for c in chunks:
        acc = np.cumsum((0,) + c)
        coords.append((acc[1:] + acc[:-1]) / 2)
    src = np.stack(np.meshgrid(*coords, indexing="ij"))
    src = src.reshape(ndim, -1).T  # shape = (ndim, nchunks)

    # Creates and extended set of points that also include the grid
    # centers projected onto the edges of the volume.
    for dim in range(ndim):
        coords[dim] = np.concatenate([[0], coords[dim], [shape[dim]]])
    src_extended = np.stack(np.meshgrid(*coords, indexing="ij"))
    src_extended = src_extended.reshape(ndim, -1).T  # shape = (ndim, npoints)

    # Gets the shifts for the extended set of points by interpolating
    # the edges as nearest-neighbors.
    shifts_extended = np.empty(src_extended.shape)
    for dim in range(ndim):
        interp = interpolate.NearestNDInterpolator(src, shifts[dim].flatten())
        shifts_extended[:, dim] = interp(*src_extended.T).T

    # Defines a transform over the entire volume on the extended set of points.
    import cupy as cp
    from skimage.transform import PiecewiseAffineTransform
    from cucim.skimage import transform
    class AffinePatch(transform.AffineTransform):
        def __call__(self,coords):
            return self._apply_mat(cp.asarray(coords), self.params)
    class PiecewiseAffineTransformPatch(transform.PiecewiseAffineTransform):
        def __call__(self,coords):
            xp = cp.get_array_module(coords)
            if xp == cp:
                coords = coords.get()
            out = np.zeros_like(coords, np.double)

            # determine triangle index for each coordinate
            simplex = self._tesselation.find_simplex(coords)

            # coordinates outside of mesh
            out[simplex == -1, :] = -1

            for index in range(len(self._tesselation.vertices)):
                # affine transform for triangle
                affine = self.affines[index]
                # all coordinates within triangle
                index_mask = simplex == index

                out[index_mask, :] = affine(coords[index_mask, :]).get()
            out = cp.asarray(out)
            return out
    sktform = PiecewiseAffineTransform()
    assert sktform.estimate(
        src_extended, src_extended - shifts_extended
    )
    cp_affines = []
    cp_inverse_affines = []
    for affine in sktform.affines:
        assert not np.any(np.isnan(affine.params))
        cp_affines.append(AffinePatch(cp.asarray(affine.params)))
    for affine in sktform.inverse_affines:
        assert not np.any(np.isnan(affine.params))
        cp_inverse_affines.append(AffinePatch(cp.asarray(affine.params)))
    tform_cp = PiecewiseAffineTransformPatch()
    tform_cp.affines = cp_affines
    tform_cp.inverse_affines = cp_inverse_affines
    tform_cp._tesselation = sktform._tesselation
    return tform_cp

def transform_chunk(chunk, orig_depth, tform, block_info=None):
    """Apply a transform function on an overlapped chunk."""
    import cupy as cp
    from cupyx.scipy import ndimage

    chunk = cp.asarray(chunk)
    ndim = chunk.ndim
    shape = chunk.shape

    offset = get_offset(ndim, orig_depth, block_info)
    offset = cp.asarray(offset)

    coords = cp.indices(shape, np.int32)
    coords = coords.reshape(ndim, -1).T
    coords += offset
    coords = tform(coords)
    coords = coords.T.reshape((-1,) + shape)

    for dim in range(ndim):
        coords[dim] -= offset[dim]

    order = 3
    prefilter = order > 1
    result = ndimage.map_coordinates(
        chunk, coords, order=order, mode="nearest", prefilter=prefilter
    )
    return cp.asnumpy(result)


def get_offset(ndim, depth, block_info):
    """Gets the chunk offset for a overlap computation."""
    depth = da.overlap.coerce_depth(ndim, depth)
    depth = np.array([depth[i] for i in range(ndim)])

    array_location = block_info[None]["array-location"]
    array_location = np.array([a[0] for a in array_location])

    chunk_location = block_info[None]["chunk-location"]

    return array_location - 2 * depth * chunk_location - depth
