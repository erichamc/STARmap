"""Stitching library."""

import dask
import dask.array as da
import numpy as np


def stitch_matrix(data, layout, stitch_channel, overlap, upsample_factor, zslice=None):
    """Stitches a matrix of dask arrays together into a single image. Matrix z-depth must be 1.

    Parameters
    ----------
    data: dct of int -> dask.Array
        Map from of fov id to dask array with dimensions (channel, z, y, x)
    layout: 3-d matrix or list
        A 3-d matrix of fov ids representing the fov spatial layout.
    stitch_channel: int
        Channel index to use for stitching
    overlap: int
        Integer number of pixels representing the border of each image to find features within.
    upsample_factor : int
        Images will be registered to within `1 / upsample_factor` of a pixel.

    zslice: slice
        Slice in z to examine for registration

    Returns
    -------
    data_stitch: dask.Array
        Fully stitched data, as a dask array with dimensions (channel, z, y, x).
    """
    layout = np.asarray(layout)
    if layout.ndim != 3:
        raise ValueError("Layout should be 3-d, but shape is %s" % layout.shape)
    if layout.shape[0] != 1:
        raise ValueError(
            "Stitching not fully implemented for 3-d tiling.  Tiling shape: %s"
            % layout.shape
        )
    if zslice is None:
        zslice = slice(None)

    data_to_register = {fov: d[stitch_channel, zslice] for fov, d in data.items()}
    coefficients, const_vec = register(
        data_to_register, layout, overlap, upsample_factor
    )

    results = solve(coefficients, const_vec, layout.shape)

    # Get the data shape from one of the FOVs
    an_fov = list(data.keys())[0]
    _, _, y_shape, x_shape = data[an_fov].shape

    y_slicing = get_slices(results[1][0].T, y_shape).T
    x_slicing = get_slices(results[2][0], x_shape)

    return stitch_slices(data, layout, y_slicing, x_slicing)


def register(data, layout, overlap, upsample_factor):
    """Find the offsets between every pair of neighboring FOV."""
    num_depth, num_row, num_col = layout.shape

    results = []
    for depth in range(num_depth):
        for row in range(num_row):
            for col in range(num_col):
                src_coords = (depth, row, col)
                for dim in range(layout.ndim):
                    if src_coords[dim] == layout.shape[dim] - 1:
                        continue
                    # Target matrix is neighbor in `layout` in direction `dim`
                    tgt_coords = np.copy(src_coords)
                    tgt_coords[dim] += 1
                    tgt_coords = tuple(tgt_coords)

                    src_fov = layout[src_coords]
                    tgt_fov = layout[tgt_coords]

                    src_slices = [slice(None), slice(None), slice(None)]
                    src_slices[dim] = slice(-overlap, None)

                    tgt_slices = [slice(None), slice(None), slice(None)]
                    tgt_slices[dim] = slice(None, overlap)

                    data_src = data[src_fov][tuple(src_slices)]
                    data_tgt = data[tgt_fov][tuple(tgt_slices)]

                    # Note: this is delayed, and will be computed in the `dask.compute` call below.
                    offset = register_fov(
                        data_src, data_tgt, dim, overlap, upsample_factor
                    )
                    results.append((src_coords, tgt_coords, offset))

    # Note that dask.compute returns a tuple, so the comma after results is necessary.
    (results,) = dask.compute(results)
    coefficients = np.zeros((layout.ndim, len(results), layout.size))
    const_vec = np.zeros((layout.ndim, len(results)))

    equation_num = 0
    for src_coords, tgt_coords, offset in results:
        if offset is None:
            continue
        # These are 1-d unique indices into layout matrix elements.
        src_index = np.ravel_multi_index(src_coords, layout.shape)
        tgt_index = np.ravel_multi_index(tgt_coords, layout.shape)

        for offset_dim in range(layout.ndim):
            coefficients[offset_dim, equation_num, src_index] = -1
            coefficients[offset_dim, equation_num, tgt_index] = 1
            const_vec[offset_dim, equation_num] = offset[offset_dim]
        equation_num += 1

    return coefficients[:, :equation_num], const_vec[:, :equation_num]


@dask.delayed
def register_fov(src_img, tgt_img, dim, overlap, upsample_factor):
    """Return offset between two images."""
    from skimage import registration

    offset, _, _ = registration.phase_cross_correlation(
        tgt_img, src_img, upsample_factor=upsample_factor
    )

    # offset, num_match = calc_shift(src_img, tgt_img)
    # if num_match < min_match:
    #     logging.warning('Warning: low # matched keypoints for matrix: %s', num_match)
    #     return None
    offset[dim] = -(overlap + offset[dim])
    return offset


# Possible 3-d sift alternative: https://github.com/bbrister/SIFT3D
# def calc_shift(img1_full, img2_full, zstep=5, ratio_limit=0.7):
#     """Return the median shift of SIFT features found in two overlapping images."""
#     if img1_full.shape != img2_full.shape:
#         raise ValueError('Shift calculation got images with different shapes: %s vs %s' %
#                          (img1_full.shape, img2_full.shape))

#     detector = cv2.SIFT_create()  # pylint: disable=no-member
#     matcher = cv2.BFMatcher_create()  # pylint: disable=no-member

#     y_diff = []
#     x_diff = []

#     for zlower in range(0, img1_full.shape[0], zstep):
#         img1 = img1_full[zlower:zlower + zstep].sum(axis=0)
#         img2 = img2_full[zlower:zlower + zstep].sum(axis=0)

#         # SIFT algo likes uint8, so normalize both images similarly.
#         maxi = max(np.amax(img1), np.max(img2))
#         img1 = (255 * (img1 / maxi)).astype(np.uint8)
#         img2 = (255 * (img2 / maxi)).astype(np.uint8)

#         kp1, des1 = detector.detectAndCompute(img1, None)
#         kp2, des2 = detector.detectAndCompute(img2, None)
#         if not kp1 or not kp2:
#             continue
#         matches = matcher.knnMatch(des1, des2, k=2)

#         # Ratio test as per Lowe's paper
#         for match_pair in matches:
#             if len(match_pair) != 2:
#                 continue
#             match0, match1 = match_pair
#             if match0.distance < ratio_limit * match1.distance:
#                 x_diff.append(kp2[match0.trainIdx].pt[0] - kp1[match0.queryIdx].pt[0])
#                 y_diff.append(kp2[match0.trainIdx].pt[1] - kp1[match0.queryIdx].pt[1])

#     return [0, np.median(y_diff), np.median(x_diff)], len(y_diff)


def solve(coefficients, const_vec, shape):
    """Solve a set of Ax=b equations, one for each dimension."""
    results = []
    for dim in range(len(shape)):
        result, _, _, _ = np.linalg.lstsq(coefficients[dim], const_vec[dim], rcond=None)
        result = (result - result[0]).reshape(
            shape
        )  # Normalize so that the first array is at 0,0,0.
        results.append(result)
    return np.stack(results)


def get_slices(coords, num_pix):
    """Return the integer-sized crops to use on each array in the original array_matrix when aligning them.

    Does not handle sub-pixel alignment, though the previous steps can calculate it.
    """
    coords = np.round(coords).astype(np.int64)
    boundaries = np.max(coords, axis=0)

    last_diff = np.max(coords[:, -1]) - np.min(coords[:, -1])

    slices = []
    for row in coords:
        row_result = []
        for col_ix, col in enumerate(row):
            left_bound = boundaries[col_ix]
            start = left_bound - col
            if col_ix == len(row) - 1:
                offset = start - last_diff
            else:
                right_bound = boundaries[col_ix + 1]
                if col_ix == 0:
                    offset = start + right_bound
                else:
                    offset = start + right_bound - left_bound
            row_result.append(slice(start, num_pix + offset))
        slices.append(row_result)
    return np.stack(slices)


def stitch_slices(data, layout, y_slicing, x_slicing):
    """Stitches an array of matrices together given a set y/x slices."""
    if layout.shape[0] != 1:
        raise ValueError(
            "Stitching not fully implemented for 3-d tiling.  Tiling shape: %s"
            % layout.shape
        )
    if y_slicing.shape != x_slicing.shape:
        raise ValueError(
            "Slicing data has inconsistent shape: y=%s, x=%s"
            % (y_slicing.shape, x_slicing.shape)
        )

    num_row, num_col = y_slicing.shape

    depth = 0
    data_matrix = []
    for row in range(num_row):
        data_row = []
        for col in range(num_col):
            fov = layout[depth, row, col]
            y_slice = y_slicing[row, col]
            x_slice = x_slicing[row, col]
            data_slice = data[fov][:, :, y_slice, x_slice]
            data_row.append(data_slice)
        data_matrix.append(data_row)
    return da.block(data_matrix)
