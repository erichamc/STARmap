"""Stitching library."""

import logging
import re
from xml.etree import ElementTree

import dask.array as da
import numpy as np
from silx.opencl import sift


def extract_layout(terastitcher_xml):
    """Return the layout of the fields as a 2d numpy matrix"""
    root = ElementTree.fromstring(terastitcher_xml)
    dims = root.find('dimensions')
    ncols = int(dims.attrib['stack_columns'])
    nrows = int(dims.attrib['stack_rows'])
    nslices = int(dims.attrib['stack_slices'])
    assert nslices == -1

    matrix = np.full((nrows, ncols), None, dtype=object)

    stacks = root.find('STACKS')
    for stack in stacks:
        col = int(stack.attrib['COL'])
        row = int(stack.attrib['ROW'])
        img = stack.attrib['IMG_REGEX']
        field_search = re.search(r'_F(?P<field>\d+)\.ims$', img)
        field = int(field_search.group('field'))
        matrix[row, col] = field
    return np.expand_dims(np.flip(matrix), 0)  # Add z-axis


def stitch_matrix(array_matrix, stitch_channel, overlap, min_match=2):
    """Stitches a matrix of dask arrays together into a single image. Matrix z-depth must be 1.

    Args:
      array_matrix: A matrix of dask arrays, each of equal size.
      stitch_channel: Channel to use for stitching
      overlap: Integer number of pixels representing the border of each image to find
               features within.
      min_match: Minimum number of features to require in a border region.  If less features
                 are found, that area is not used in final solving of border regions.

    Returns:
      dask array representing fully stitched image.
    """
    if array_matrix.shape[0] != 1:
        raise ValueError('Stitching not fully implemented for 3-d tiling.  Tiling shape: %s' % array_matrix.shape)

    if array_matrix[0, 0, 0].ndim != 4:
        raise ValueError('Stitching is done on 4-d matrices only (channel is required)')

    _, _, y_shape, x_shape = array_matrix[0, 0, 0].shape

    coefficients, const_vec = register(array_matrix, stitch_channel, overlap, min_match)

    results = solve(coefficients, const_vec, array_matrix.shape)
    results = np.round(results).astype(np.int)

    y_slicing = get_slices(results[1][0].T, y_shape).T
    x_slicing = get_slices(results[2][0], x_shape)

    return stitch_slices(array_matrix, y_slicing, x_slicing)


def register(array_matrix, stitch_channel, overlap, min_match):
    """Measure the overlap at each border between neighboring arrays in a 3-d matrix of arrays."""
    num_depth, num_row, num_col = array_matrix.shape

    coefficients = []
    const_vec = []

    for depth in range(num_depth):
        for row in range(num_row):
            for col in range(num_col):
                src_coords = (depth, row, col)
                for dim in range(array_matrix.ndim):
                    if src_coords[dim] == array_matrix.shape[dim] - 1:
                        continue

                    tgt_coords = np.copy(src_coords)
                    tgt_coords[dim] += 1

                    src_img = array_matrix[tuple(src_coords)][stitch_channel]
                    tgt_img = array_matrix[tuple(tgt_coords)][stitch_channel]

                    src_slices = [slice(None), slice(None), slice(None)]
                    src_slices[dim] = slice(-overlap, None)

                    tgt_slices = [slice(None), slice(None), slice(None)]
                    tgt_slices[dim] = slice(None, overlap)

                    src_img = src_img[tuple(src_slices)].compute()
                    tgt_img = tgt_img[tuple(tgt_slices)].compute()

                    # NOTE(roat): Found that register_translation was biased depending on amount of overlap.
                    # offset, _, _ = feature.register_translation(src_img, tgt_img, upsample_factor=upsample_factor)
                    offset, num_match = calc_shift(src_img, tgt_img)
                    if num_match < min_match:
                        logging.warning('Warning: low # matched keypoints for matrix coords=%s, dim=%s: %s', src_coords,
                                        dim, num_match)

                    offset[dim] = -(overlap + offset[dim])

                    src_index = calculate_index(src_coords, array_matrix.shape)
                    tgt_index = calculate_index(tgt_coords, array_matrix.shape)

                    coef = np.zeros((array_matrix.ndim, array_matrix.size))
                    cvec = np.zeros(array_matrix.ndim)

                    for offset_dim in range(array_matrix.ndim):
                        coef[offset_dim, src_index] = -1
                        coef[offset_dim, tgt_index] = 1
                        cvec[offset_dim] = offset[offset_dim]

                    coefficients.append(coef)
                    const_vec.append(cvec)

    coefficients = np.stack(coefficients, axis=1)
    const_vec = np.stack(const_vec, axis=1)
    return coefficients, const_vec


def calculate_index(coords, dims):
    """Returns the linear index of a 3d index."""
    return coords[2] + dims[2] * (coords[1] + dims[1] * coords[0])


def calc_shift(im1, im2, devicetype='GPU'):
    """Return the median shift of SIFT features found in two overlapping images."""
    im1 = im1.sum(axis=0)
    im2 = im2.sum(axis=0)

    sift_ocl = sift.SiftPlan(shape=im1.shape, dtype=im1.dtype, devicetype=devicetype)
    keypoints1 = sift_ocl.keypoints(im1)
    keypoints2 = sift_ocl.keypoints(im2)

    match_plan = sift.MatchPlan(devicetype=devicetype)
    match = match_plan.match(keypoints1, keypoints2)
    #logging.info("Number of Keypoints with for image 1 : %i, For image 2 : %i, Matching keypoints: %i" %
    #      (keypoints1.size, keypoints1.size, match.shape[0]))
    return [0, np.median(match[:, 1].y - match[:, 0].y), np.median(match[:, 1].x - match[:, 0].x)], match.shape[0]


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


def stitch_slices(array_matrix, y_slicing, x_slicing):
    """Stitches an array of matrices together given a set y/x slices.

    Ignores the z-dimension.
    """
    _, num_row, num_col = array_matrix.shape
    depth = 0
    data_matrix = []
    for row in range(num_row):
        data_row = []
        for col in range(num_col):
            arr = array_matrix[depth, row, col]
            y_slice = y_slicing[row, col]
            x_slice = x_slicing[row, col]
            data = arr[:, :, y_slice, x_slice]
            data_row.append(data)
        data_matrix.append(data_row)
    return da.block(data_matrix)
