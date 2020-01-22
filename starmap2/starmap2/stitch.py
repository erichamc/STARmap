"""Stitching library."""

import logging
import re
from xml.etree import ElementTree

import cv2
import dask
import dask.array as da
import numpy as np


def extract_layout(terastitcher_xml):
    """Return the layout of the fields as a 2d numpy matrix"""
    root = ElementTree.fromstring(terastitcher_xml)
    dims = root.find('dimensions')
    ncols = int(dims.attrib['stack_columns'])
    nrows = int(dims.attrib['stack_rows'])
    nslices = int(dims.attrib['stack_slices'])
    assert nslices == -1

    matrix = np.full((nrows, ncols), -1, dtype=np.int)

    stacks = root.find('STACKS')
    for stack in stacks:
        col = int(stack.attrib['COL'])
        row = int(stack.attrib['ROW'])
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        field = int(field_search.group('field'))
        matrix[row, col] = field
    return np.expand_dims(np.flip(matrix), 0)  # Add z-axis


def stitch_matrix(data, layout, stitch_channel, overlap, min_match):
    """Stitches a matrix of dask arrays together into a single image. Matrix z-depth must be 1.

    Args:
      data: 5d data matrix with dimensions (fov, channel, z, y, x)
      layout: A matrix of fov ids representing the fov spatial layout.
      stitch_channel: Channel to use for stitching
      overlap: Integer number of pixels representing the border of each image to find
               features within.
      min_match: Minimum number of features to require in a border region.  If less features
                 are found, that area is not used in final solving of border regions.

    Returns:
      dask array representing fully stitched image.
    """
    if layout.shape[0] != 1:
        raise ValueError('Stitching not fully implemented for 3-d tiling.  Tiling shape: %s' % layout.shape)

    coefficients, const_vec = register(data[:, stitch_channel], layout, overlap, min_match)

    results = solve(coefficients, const_vec, layout.shape)
    results = np.round(results).astype(np.int)

    _, _, _, y_shape, x_shape = data.shape

    y_slicing = get_slices(results[1][0].T, y_shape).T
    x_slicing = get_slices(results[2][0], x_shape)

    return stitch_slices(data, layout, y_slicing, x_slicing)


def register(data, layout, overlap, min_match):
    """Find the offsets between every pair of neighboring FOV.

    Args:
      data: 4d data matrix with dimensions (fov, z, y, x)
    """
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

                    src_slices = [src_fov, slice(None), slice(None), slice(None)]
                    src_slices[dim + 1] = slice(-overlap, None)

                    tgt_slices = [tgt_fov, slice(None), slice(None), slice(None)]
                    tgt_slices[dim + 1] = slice(None, overlap)

                    data_src = data[tuple(src_slices)]
                    data_tgt = data[tuple(tgt_slices)]

                    # Note: this is delayed, and will be computed in the `dask.compute` call below.
                    offset = register_fov(data_src, data_tgt, dim, overlap, min_match)
                    results.append((src_coords, tgt_coords, offset))

    # Note that dask.compute returns a tuple, so the comma after results is necessary.
    results, = dask.compute(results)

    coefficients = np.zeros((layout.ndim, len(results), layout.size))
    const_vec = np.zeros((layout.ndim, len(results)))

    for eq_num, (src_coords, tgt_coords, offset) in enumerate(results):
        # These are 1-d unique indices into layout matrix elements.
        src_index = calculate_index(src_coords, layout.shape)
        tgt_index = calculate_index(tgt_coords, layout.shape)

        for offset_dim in range(layout.ndim):
            coefficients[offset_dim, eq_num, src_index] = -1
            coefficients[offset_dim, eq_num, tgt_index] = 1
            const_vec[offset_dim, eq_num] = offset[offset_dim]

    return coefficients, const_vec


@dask.delayed
def register_fov(src_img, tgt_img, dim, overlap, min_match):
    # NOTE(roat): Found that register_translation was biased depending on amount of overlap.
    # offset, _, _ = feature.register_translation(src_img, tgt_img, upsample_factor=upsample_factor)
    offset, num_match = calc_shift(src_img, tgt_img)
    if num_match < min_match:
        logging.warning('Warning: low # matched keypoints for matrix: %s', num_match)
    offset[dim] = -(overlap + offset[dim])
    return offset


def calculate_index(coords, dims):
    """Returns the linear index of a 3d index."""
    return coords[2] + dims[2] * (coords[1] + dims[1] * coords[0])


def calc_shift(img1_full, img2_full, step=5, skip_edges=10):
    """Return the median shift of SIFT features found in two overlapping images."""
    if img1_full.shape != img2_full.shape:
        raise ValueError('Shift calculation got images with different shapes: %s vs %s' %
                         (img1_full.shape, img2_full.shape))

    detector = cv2.xfeatures2d.SIFT_create()
    matcher = cv2.BFMatcher_create()

    y_diff = []
    x_diff = []

    for zlower in range(skip_edges, img1_full.shape[0] - skip_edges, step):
        img1 = img1_full[zlower:zlower + step].sum(axis=0)
        img2 = img2_full[zlower:zlower + step].sum(axis=0)

        # SIFT algo likes uint8, so normalize both images similarly.
        maxi = max(np.amax(img1), np.max(img2))
        img1 = (256 * (img1 / maxi)).astype(np.uint8)
        img2 = (256 * (img2 / maxi)).astype(np.uint8)

        kp1, des1 = detector.detectAndCompute(img1, None)
        kp2, des2 = detector.detectAndCompute(img2, None)
        matches = matcher.knnMatch(des1, des2, k=2)

        # Ratio test as per Lowe's paper
        for match0, match1 in matches:
            if match0.distance < 0.7 * match1.distance:
                x_diff.append(kp2[match0.trainIdx].pt[0] - kp1[match0.queryIdx].pt[0])
                y_diff.append(kp2[match0.trainIdx].pt[1] - kp1[match0.queryIdx].pt[1])

    return [0, np.median(y_diff), np.median(x_diff)], len(y_diff)


def solve(coefficients, const_vec, shape):
    """Solve a set of Ax=b equations, one for each dimension."""
    results = []
    for dim in range(len(shape)):
        result, _, _, _ = np.linalg.lstsq(coefficients[dim], const_vec[dim], rcond=None)
        result = (result - result[0]).reshape(shape)  # Normalize so that the first array is at 0,0,0.
        results.append(result)
    return np.stack(results)


def get_slices(coords, num_pix):
    """Return the integer-sized crops to use on each array in the original array_matrix when aligning them.

    We do not yet deal with sub-pixel alignment, though the previous steps can calculate it.
    """
    boundaries = np.max(coords, axis=0).astype(int)

    last_diff = np.max(coords[:, -1]) - np.min(coords[:, -1])

    slices = []
    for row in coords:
        row_result = []
        for col_ix in range(len(row)):
            left_bound = boundaries[col_ix]
            start = left_bound - row[col_ix]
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
    """Stitches an array of matrices together given a set y/x slices.

    Ignores the z-dimension.

    Args:
      data: 5d data matrix with dimensions (fov, channel, z, y, x)
    """
    if y_slicing.shape != x_slicing.shape:
        raise ValueError('Slicing data has inconsistent shape: y=%s, x=%s' % (y_slicing.shape, x_slicing.shape))

    num_row, num_col = y_slicing.shape

    depth = 0
    data_matrix = []
    for row in range(num_row):
        data_row = []
        for col in range(num_col):
            fov = layout[depth, row, col]
            y_slice = y_slicing[row, col]
            x_slice = x_slicing[row, col]
            data_slice = data[fov, :, :, y_slice, x_slice]
            data_row.append(data_slice)
        data_matrix.append(data_row)
    return da.block(data_matrix)
