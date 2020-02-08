"""Stitching library."""

import contextlib
import logging
import os
import re
import subprocess
import tempfile

import cv2
import dask
import dask.array as da
import numpy as np
from skimage.io import imread

from . import io, raw_data, storage

RES_RE = re.compile(r'RES\((?P<y>\d+)x(?P<x>\d+)x(?P<z>\d+)\)$')
OUTPUT_SUBDIR = 'stitched'  # Sub-directory to do stitching within


def stitch_dataset_adjacent(data_dct, layout):
    data_adjacent_dct = {}
    for rnd, data_rnd in data_dct.items():
        data_adjacent_dct[rnd] = da.block([[[data_rnd[fov] for fov in row] for row in col] for col in layout])
    return data_adjacent_dct


def terastitch(data_dir, dataset, round_dct, merge_channel=0, num_converter_threads=1, cleanup=True):
    is_gcs = data_dir.startswith('gs://')
    results = {}
    for rnd, round_name in round_dct.items():
        if is_gcs:
            results[rnd] = terastitch_round_remote(data_dir, dataset, round_name, merge_channel, num_converter_threads,
                                                   cleanup)
        else:
            results[rnd] = terastitch_round_local(data_dir, dataset, round_name, merge_channel, num_converter_threads)
    return results


@dask.delayed
def terastitch_round_remote(data_dir, dataset, round_name, merge_channel=0, num_converter_threads=1, cleanup=True):
    round_prefix = raw_data.round_prefix(data_dir, dataset, round_name)
    transfers = io.sm_glob(round_prefix + '*')

    if cleanup:
        context_mgr = tempfile.TemporaryDirectory(dir='.')
    else:
        td_ctx = tempfile.mkdtemp(dir='.')
     context_mgr = contextlib.nullcontext(td_ctx)

    stitched_dir = tempfile.mkdtemp(dir='.defpath')

    with context_mgr as temp_dir:
        cmd = ['gsutil', '-m', 'cp'] + list(transfers) + [temp_dir]
        for output_line in execute(cmd):
            print(output_line, end='')
        round_prefix = io.sm_join(temp_dir, round_name)
        return terastitch_round(round_prefix, stitched_dir, merge_channel, num_converter_threads)


@dask.delayed
def terastitch_round_local(data_dir, dataset, round_name, merge_channel=0, num_converter_threads=1):
    round_prefix = raw_data.round_prefix(data_dir, dataset, round_name)
    stitched_dir = io.sm_join(io.sm_dirname(round_prefix), 'stitched')
    return terastitch_round(round_prefix, stitched_dir, merge_channel, num_converter_threads)


def terastitch_round(round_prefix, stitched_dir, merge_channel=0, num_converter_threads=1):
    resolution, shape, _, dtype = raw_data.ims_metadata(round_prefix)
    xml_fname = round_prefix + '.xml'
    bat_fname = round_prefix + '.bat'
    alignment_params = storage.stitch_metadata(bat_fname)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    stitch_bin = io.sm_join(dir_path, 'stitch.sh')
    cmd = [stitch_bin, xml_fname, str(merge_channel), alignment_params, OUTPUT_SUBDIR, str(num_converter_threads)]

    for output_line in execute(cmd):
        print(output_line, end='')

    tiffs = io.sm_glob(io.sm_join(stitched_dir, '*', '*', '*', '*', '*.tif'))
    if not tiffs:
        raise RuntimeError('No output found from terastitcher')
    return stitched_dir, resolution, shape, dtype


@dask.delayed
def terastitch_data(stitched_dir, fixed_shape, dtype):
    res_dirs = io.sm_listdir(stitched_dir)
    if len(res_dirs) != 1:
        raise ValueError('Expect exactly 1 resolution directory, got: %s' % res_dirs)
    match = RES_RE.search(res_dirs[0])
    if not match:
        raise ValueError('Could not parse resolution directory: %s' % res_dirs[0])
    full_shape_zyx = np.array(match.group('z', 'y', 'x'), dtype=np.int)

    num_channels = len(io.sm_glob(io.sm_join(stitched_dir, res_dirs[0], 'CH_*')))
    logging.info('Reading Terastitcher tiff files with full_shape_zyx=%s and num_colors=%s', full_shape_zyx,
                 num_channels)

    remainders = full_shape_zyx % fixed_shape

    ch_arrays = []
    curr_shape = list(fixed_shape)

    for channel in range(num_channels):
        ch_dir = io.sm_join(stitched_dir, res_dirs[0], f'CH_{channel}')
        y_dirs = [io.sm_join(ch_dir, f) for f in io.sm_listdir(ch_dir) if f != 'mdata.bin']
        y_dirs = list(reversed(terastitcher_order(y_dirs)))  # Not sure why we need to reverse
        y_arrays = []
        for y_index, y_dir in enumerate(y_dirs):
            is_y_last = y_index == len(y_dirs) - 1
            curr_shape[1] = remainders[1] if (is_y_last and remainders[1]) else fixed_shape[1]
            x_dirs = [io.sm_join(y_dir, f) for f in io.sm_listdir(y_dir)]
            x_dirs = terastitcher_order(x_dirs)
            x_arrays = []
            for x_index, x_dir in enumerate(x_dirs):
                is_x_last = (x_index == len(x_dirs) - 1)
                curr_shape[2] = remainders[2] if (is_x_last and remainders[2]) else fixed_shape[2]
                z_files = [io.sm_join(x_dir, f) for f in io.sm_listdir(x_dir)]
                z_files = terastitcher_order(z_files)
                z_arrays = []
                for z_index, filename in enumerate(z_files):
                    is_z_last = (z_index == len(z_files) - 1)
                    curr_shape[0] = remainders[0] if (is_z_last and remainders[0]) else fixed_shape[0]
                    filename = io.sm_join(x_dir, filename)
                    logging.info('Reading shape=%s from filename=%s', curr_shape, filename)
                    delayed_image = dask.delayed(imread)(filename)
                    z_arrays.append(da.from_delayed(delayed_image, dtype=dtype, shape=curr_shape))
                x_arrays.append(da.concatenate(z_arrays, axis=0))
            y_arrays.append(da.concatenate(x_arrays, axis=2))
        ch_arrays.append(da.concatenate(y_arrays, axis=1))
    return da.stack(ch_arrays)


def terastitcher_order(dir_list):
    """Order a directory level created by terastitcher in increasing order for stacking.

    TIFF output from terastitcher creates nested y/x/z directories, with ranges of 6-digit numbers
    to indicate what datta is in a directory.
    """
    try:
        basenames = [os.path.basename(b) for b in dir_list]
        basenames = [os.path.splitext(b)[0] for b in basenames]

        def tera_str2int(val):
            index = val.find('-')
            if index >= 0:
                val = val[index:]
            return int(val)

        basenames = [b.split('_') for b in basenames]
        basenames = [[tera_str2int(p) for p in b] for b in basenames]

        basenames = [(i, b) for i, b in enumerate(basenames)]
        basenames = sorted(basenames, key=lambda x: x[1])

        result = [dir_list[b[0]] for b in basenames]
    except:
        logging.error('Could not correctly order dir_list: %s\n', '\n'.join(dir_list))
        raise
    return result


def execute(cmd):
    """Runs a command and simultaneously captures and provides the command's output."""
    popen = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    for stdout_line in iter(popen.stdout.readline, ""):
        yield stdout_line
    popen.stdout.close()
    return_code = popen.wait()
    logging.info('Return code is %d', return_code)
    if return_code:
        raise subprocess.CalledProcessError(return_code, cmd)


def stitch_dataset(data_dct, layout, stitch_channels_dct, stitch_overlap, stitch_min_match, stitch_zslice):
    data_stitched = {}
    data_shape = []
    for rnd, data_rnd in data_dct.items():
        logging.info('Solving stitching for round %s', rnd)
        stitch_channel = stitch_channels_dct[rnd]
        data_stitched_rnd = stitch_matrix(data_rnd, layout, stitch_channel, stitch_overlap, stitch_min_match,
                                          stitch_zslice)
        data_stitched[rnd] = data_stitched_rnd
        data_shape.append(data_stitched_rnd.shape[1:])

    # Crop all rounds to the same shape.
    min_shape = np.min(data_shape, axis=0)
    crop_slices = (slice(None), ) + tuple(slice(None, v) for v in min_shape)
    return {rnd: data_rnd[crop_slices] for rnd, data_rnd in data_stitched.items()}


def stitch_matrix(data, layout, stitch_channel, overlap, min_match, zslice=slice(None)):
    """Stitches a matrix of dask arrays together into a single image. Matrix z-depth must be 1.

    Args:
      data: dictionary of fov id to 4d data matrix with dimensions (channel, z, y, x)
      layout: A matrix of fov ids representing the fov spatial layout.
      stitch_channel: Channel to use for stitching
      overlap: Integer number of pixels representing the border of each image to find
               features within.
      min_match: Minimum number of features to require in a border region.  If less features
                 are found, that area is not used in final solving of border regions.

    Returns:
      dask array representing fully stitched image.
    """
    if layout.ndim != 3:
        raise ValueError('Layout should be 3-d, but shape is %s' % layout.shape)
    if layout.shape[0] != 1:
        raise ValueError('Stitching not fully implemented for 3-d tiling.  Tiling shape: %s' % layout.shape)

    data_to_register = {fov: d[stitch_channel, zslice] for fov, d in data.items()}
    coefficients, const_vec = register(data_to_register, layout, overlap, min_match)

    results = solve(coefficients, const_vec, layout.shape)
    results = np.round(results).astype(np.int)

    # Get the data shape from one of the FOVs
    an_fov = list(data.keys())[0]
    _, _, y_shape, x_shape = data[an_fov].shape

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

                    src_slices = [slice(None), slice(None), slice(None)]
                    src_slices[dim] = slice(-overlap, None)

                    tgt_slices = [slice(None), slice(None), slice(None)]
                    tgt_slices[dim] = slice(None, overlap)

                    data_src = data[src_fov][tuple(src_slices)]
                    data_tgt = data[tgt_fov][tuple(tgt_slices)]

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


def calc_shift(img1_full, img2_full, zstep=5, ratio_limit=0.7):
    """Return the median shift of SIFT features found in two overlapping images."""
    if img1_full.shape != img2_full.shape:
        raise ValueError('Shift calculation got images with different shapes: %s vs %s' %
                         (img1_full.shape, img2_full.shape))

    detector = cv2.xfeatures2d.SIFT_create()  # pylint: disable=no-member
    matcher = cv2.BFMatcher_create()  # pylint: disable=no-member

    y_diff = []
    x_diff = []

    for zlower in range(0, img1_full.shape[0], zstep):
        img1 = img1_full[zlower:zlower + zstep].sum(axis=0)
        img2 = img2_full[zlower:zlower + zstep].sum(axis=0)

        # SIFT algo likes uint8, so normalize both images similarly.
        maxi = max(np.amax(img1), np.max(img2))
        img1 = (256 * (img1 / maxi)).astype(np.uint8)
        img2 = (256 * (img2 / maxi)).astype(np.uint8)

        kp1, des1 = detector.detectAndCompute(img1, None)
        kp2, des2 = detector.detectAndCompute(img2, None)
        if not kp1 or not kp2:
            continue
        matches = matcher.knnMatch(des1, des2, k=2)

        # Ratio test as per Lowe's paper
        for match_pair in matches:
            if len(match_pair) != 2:
                continue
            match0, match1 = match_pair
            if match0.distance < ratio_limit * match1.distance:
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
            data_slice = data[fov][:, :, y_slice, x_slice]
            data_row.append(data_slice)
        data_matrix.append(data_row)
    return da.block(data_matrix)
