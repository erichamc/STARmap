"""Computation routines for StarMap."""

import dask
import dask.array as da
import dask.dataframe as dd
from dask_image import ndfilters, ndmeasure
import h5py
import numpy as np
from numba import jit
from numpy import fft
#from scipy import fft
from numpy import ma
import pandas as pd
from scipy import ndimage
from scipy import stats
import skimage
from skimage import feature, morphology, transform
import skimage.filters
import skimage.io

from starmap.stitching import flip_xml


def main():
    """Start analyzing data."""
    image = read_raw()

    registered = register(image)

    # Detect on raw data, instead of registered data.  They
    # are the same for the base round, since the base round does not
    # move during registration.  This allows detection to run in parallel
    # with registration.
    image_detect = image[REGISTER_BASE_ROUND][REGISTER_CHANNEL]

    filtered, nuclei_mask = nuclei_detect(image_detect)
    labelled_maxima, nuclei = nuclei_segment(filtered, nuclei_mask)
    cells = cell_body_segment(nuclei)

    thresholds, sig_pixels, signal, final_mask = signal_detection(registered, cells)

    return registered, filtered, nuclei_mask, labelled_maxima, nuclei, cells, thresholds, sig_pixels, signal, final_mask


# DATA SOURCE
class DataReadError(Exception):
    """Error during StarMap Data Read."""


DATA_CHUNKS = ('auto', 512, 512)
DATASET = '20191009OFC2sec2A1'
NUM_CHANNELS = 5
ROUNDS = [
    '2019-11-25_06.30.13',
    '2019-11-25_14.04.58',
    '2019-11-25_21.39.32',
    '2019-11-26_05.14.18',
    '2019-11-26_12.48.57',
    '2019-11-26_20.23.42',
    '2019-11-27_03.58.33',
    '2019-11-27_11.33.14',
    #   '2019-11-27_19.07.55',
]


def read_raw():
    """Open incoming data as dask array."""
    # Take layout from round 0
    rnd_0_xml = open(f'/media/ssd/data/raw/{DATASET}/{ROUNDS[0]}_{DATASET}.xml').read()
    layout = np.flip(flip_xml.extract_layout(rnd_0_xml))

    # Take image info from round0, fov0
    fov_00_file = h5py.File(f'/media/ssd/data/raw/{DATASET}/{ROUNDS[0]}_{DATASET}_F00.ims', 'r')
    img_md = fov_00_file['DataSetInfo/Image']

    zmax = int(img_md.attrs['Z'].tostring())
    ymax = int(img_md.attrs['Y'].tostring())
    xmax = int(img_md.attrs['X'].tostring())

    voxel_size_nm = np.zeros(3, np.int)
    for dim_index, dim_name in enumerate(['X', 'Y', 'Z']):
        ext_max = float(img_md.attrs['ExtMax%d' % dim_index].tostring())
        ext_min = float(img_md.attrs['ExtMin%d' % dim_index].tostring())
        extent = ext_max - ext_min
        pixels = int(img_md.attrs[dim_name].tostring())
        voxel_size_nm[dim_index] = 1000 * extent / pixels

    data_rnds = []
    for round_name in ROUNDS:
        data_rows = []
        for row in range(layout.shape[0]):
            data_cols = []
            for col in range(layout.shape[1]):
                fov = layout[row][col]
                if fov not in {10, 11, 12, 13}:  # {0, 1, 6, 7, 10, 11, 12, 13}:
                    continue
                fov_file = h5py.File(f'/media/ssd/data/raw/{DATASET}/{round_name}_{DATASET}_F{fov:02}.ims', 'r')
                timepoint = fov_file[f'DataSet/ResolutionLevel 0/TimePoint 0']
                data_chns = []
                for chn in range(NUM_CHANNELS):
                    data_chn = da.from_array(timepoint[f'Channel {chn}/Data'], chunks=DATA_CHUNKS)
                    data_chn = data_chn[:zmax, :ymax, :xmax]
                    data_chns.append(data_chn)
                data_fov = da.stack(data_chns)  # Channels are stacked into new dimension
                data_cols.append(data_fov)
            if data_cols:
                data_row = da.concatenate(data_cols, axis=3)  # 3=x in czyx
                data_rows.append(data_row)
        if data_rows:
            data_rnd = da.concatenate(data_rows, axis=2)  # 2=y in czyx
            data_rnds.append(data_rnd)
    if not data_rnds:
        raise DataReadError('No data requested')
    data = da.stack(data_rnds)  # Rounds are stacked into new dimension
    print('Data has shape', data.shape)
    print('Data has chunksize', data.chunksize)
    return data, voxel_size_nm


# REGISTRATION
REGISTER_DEPTH = 96
REGISTER_UPSAMPLE = 1
REGISTER_CHANNEL = 4
REGISTER_BASE_ROUND = 1


# TODO: Calculate registration data first and broadcast shifts to all channels and do shifts in total parallelism
def register(image):
    """Register to single round, using a particular channel in each round."""
    # Have one chunk each along the round and channel dimensions
    image_reg = image.rechunk((-1, -1, None, 128, 128))
    result = image_reg.map_overlap(register_fn, depth=(0, 0, 0, REGISTER_DEPTH, REGISTER_DEPTH), dtype=image.dtype)
    return result


def register_fn(image):
    """Register to single round, using a particular channel in each round."""
    base_fft = fft.fftn(image[REGISTER_BASE_ROUND, REGISTER_CHANNEL])
    for chunk_round in range(image.shape[0]):
        if chunk_round == REGISTER_BASE_ROUND:
            continue
        rnd_fft = fft.fftn(image[chunk_round, REGISTER_CHANNEL])
        shift_3d, _, _ = feature.register_translation(base_fft, rnd_fft, REGISTER_UPSAMPLE, space='fourier')
        for channel in range(image.shape[1]):
            image[chunk_round, channel] = ndimage.shift(image[chunk_round, channel], shift_3d)
    return image


# NUCLEI DETECTION

MEDIAN_FILTER_SIZE = (2, 8, 8)
#MEDIAN_FILTER_SIZE = (1, 2, 2)
GAUSS_FILTER_SIGMA = (1, 4, 4)
THRESHOLD_SAMPLES = 100 * 1000
#THRESHOLD_SAMPLES = 10 * 1000
CLIP_SIGMA = 4
HYST_LO = 5
HYST_HI = 8
NUCLEI_DETECT_DEPTH = (10, 40, 40)
#NUCLEI_DETECT_DEPTH = (5, 20, 20)


def nuclei_detect(image):
    """Detect nuclei in image.  Returns filtered image and nuclei mask."""
    filtered = rescale_intensity(image)
    filtered = ndfilters.median_filter(filtered, size=MEDIAN_FILTER_SIZE)
    filtered = ndfilters.gaussian_filter(filtered, sigma=GAUSS_FILTER_SIGMA)
    sample = da.random.choice(filtered.ravel(), THRESHOLD_SAMPLES)
    thresholds = dask.delayed(hyst_thresholds_fn)(sample)
    nuclei = filtered.map_overlap(apply_hyst_thresholds_fn,
                                  thresholds=thresholds,
                                  depth=NUCLEI_DETECT_DEPTH,
                                  dtype=np.bool)
    return filtered, nuclei


def rescale_intensity(arr):
    """Recsale image to a float with range 0->1"""
    imin = arr.min()
    imax = arr.max()
    return (arr.astype(np.float32) - imin) / (imax - imin)


def hyst_thresholds_fn(sample):
    """Get thresholds for detecting nuclei from a sample of pixel values."""
    _, clip_lo, clip_hi = stats.sigmaclip(sample, CLIP_SIGMA, CLIP_SIGMA)
    bg_mean = (clip_lo + clip_hi) / 2
    bg_sigma = (clip_hi - clip_lo) / (2 * CLIP_SIGMA)
    hysteresis_lo = bg_mean + HYST_LO * bg_sigma
    hysteresis_hi = bg_mean + HYST_HI * bg_sigma
    return hysteresis_lo, hysteresis_hi


def apply_hyst_thresholds_fn(image, thresholds):
    """Apply skimage hysteresis threshold."""
    lower, upper = thresholds
    return skimage.filters.apply_hysteresis_threshold(image, lower, upper)


# NUCLEI SEGMENTATION
NUCLEI_SEG_MAXIMA_DEPTH = (4, 12, 12)
NUCLEI_SEG_MAXIMA_FOOTPRINT = np.ones((4, 12, 12))
NUCLEI_SEG_LABEL_STRUCTURE = np.ones((3, 3, 3))
NUCLEI_SEG_WATERSHED_CONNECTIVTY = 3
NUCLEI_SEG_WATERSHED_DEPTH = (5, 20, 20)


def nuclei_segment(image, mask):
    """Segment nuclei in image, given a nuclei mask (mask has True=nuclei present)."""
    maxima = map_overlap_multi(maxima_fn,
                               image,
                               mask,
                               depth=NUCLEI_SEG_MAXIMA_DEPTH,
                               footprint=NUCLEI_SEG_MAXIMA_FOOTPRINT)
    labelled_maxima, _ = ndmeasure.label(maxima, structure=NUCLEI_SEG_LABEL_STRUCTURE)
    shed_surface = image.max() - image
    nuclei = map_overlap_multi(watershed_fn,
                               shed_surface,
                               labelled_maxima,
                               mask,
                               connectivity=NUCLEI_SEG_WATERSHED_CONNECTIVTY,
                               depth=NUCLEI_SEG_WATERSHED_DEPTH,
                               dtype=np.uint32)
    return labelled_maxima.astype(np.uint32), nuclei.astype(np.uint32)


def maxima_fn(image, mask, footprint):
    """Find local maxima in the masked region of an image, using footprint as local search space."""
    return feature.peak_local_max(image, indices=False, footprint=footprint, labels=mask)
    # mahotas.regmax(image, Bc=footprint)  # Slower, no masking (supports masked array?), but probably better


def watershed_fn(image, markers, labels, connectivity):
    """Run watershed over each object detected in image."""
    object_slices = ndimage.find_objects(labels)
    segments = np.zeros_like(markers, dtype=np.uint32)
    for oslice in object_slices:
        # TODO: Make may contain parts of other objects.  Remove other objects.
        mask = labels[oslice]
        shed = morphology.watershed(image[oslice], markers=markers[oslice], connectivity=connectivity, mask=mask)
        segments[oslice] = shed
    return segments


# CELL BODY SEGMENTATION
CELL_SEG_ITERATIONS = 2
CELL_SEG_FOOTPRINT = [1, 5, 5]


def cell_body_segment(labels):
    """Iteratively dilate labels of image, using footprint to dilate each pixel in each iteration."""
    cell_segment_footprint_shape = 1 + 2 * np.array(CELL_SEG_FOOTPRINT)
    cell_segment_footprint = np.zeros(cell_segment_footprint_shape, dtype=np.bool)
    cell_segment_footprint[1 + cell_segment_footprint_shape[0] // 2, :, :] = True
    cell_segment_footprint[:, 1 + cell_segment_footprint_shape[1] // 2, :] = True
    cell_segment_footprint[:, :, 1 + cell_segment_footprint_shape[2] // 2] = True

    depth = tuple(np.array(cell_segment_footprint.shape) // 2)

    for iteration in range(CELL_SEG_ITERATIONS):
        obj_to_dilate = cells if iteration else labels
        cells = obj_to_dilate.map_overlap(dilate_labels_fn,
                                          depth=depth,
                                          dtype=obj_to_dilate.dtype,
                                          footprint=cell_segment_footprint)
    return cells


def dilate_labels_fn(labels, footprint):
    """Dilate labels using footprint.  In overlap context, largest label wins."""
    # Use maximum filter on labels to create a dilated image in which the maximum label "wins" in contested regions.
    labels_max = ndimage.filters.maximum_filter(labels, footprint=footprint)

    # Create a corresponding image where the minimum label "wins" in contested regions.
    dtype_max = np.iinfo(labels.dtype).max
    labels_min = np.where(labels == 0, dtype_max, labels)  # Change background to max value
    labels_min = ndimage.filters.minimum_filter(labels_min, footprint=footprint)

    # Find regions where max & min agree.  This are where the regions between labels are correct.
    # If there is disagreement, go with the value from the original chunk OR the maximum label value wins.
    labels_fall_back = np.where(labels == 0, labels_max, labels)
    return np.where(labels_max == labels_min, labels_max, labels_fall_back)


# SIGNAL DETECTION
SIGNAL_DETECT_SIGMA_MULTIPLIER = 8
SIGNAL_DETECT_BG_SIGMA = 2
SIGNAL_DETECT_SAMPLES = 100 * 1000


class SignalDetectError(Exception):
    "Error in running signal detection analysis"


def signal_detection(image, labels):
    """Calculate signal in image, given cell labels."""
    # Labels are just zyx are the same for all rounds and channels.
    assert image.shape[2:] == labels.shape

    # Rechunk so that each (round, channel) is processed independently.  Only one
    # analysis needs alternative chunking.
    image = image.rechunk((1, 1, None, None, None))
    if image.chunks[2:] != labels.chunks:
        raise SignalDetectError('Image chunks do not equal labels chunks:\n%s\n%s' % (image.chunks[2:], labels.chunks))

    thresholds = {}
    for rnd in range(image.shape[0]):
        thresholds[rnd] = {}
        for chn in range(image.shape[1]):
            sample = da.random.choice(image[rnd, chn].ravel(), SIGNAL_DETECT_SAMPLES)
            thresholds[rnd][chn] = dask.delayed(thresholds_fn)(sample)

    sig_pixels = image.map_blocks(sig_pixels_fn, thresholds, dtype=np.bool)

    signal = image.map_blocks(signal_fn, thresholds, dtype=np.float)

    mask_chunks = (image.shape[0], 1, None, None, None)
    final_mask = da.map_blocks(final_mask_fn, signal.rechunk(mask_chunks), sig_pixels.rechunk(mask_chunks))

    final_mask = final_mask.rechunk(image.chunks)
    #df_stats = calculate_stats(image, labels, final_mask)
    #print('Adding delayed tasks for the dataframe')
    #df_stats = dd.from_delayed(df_stats).groupby(['round', 'channel', 'label']).sum()

    return thresholds, sig_pixels, signal, final_mask


def thresholds_fn(sample):
    """Get sigma clipped range of sample."""
    _, clip_lo, clip_hi = stats.sigmaclip(sample, SIGNAL_DETECT_BG_SIGMA, SIGNAL_DETECT_BG_SIGMA)
    return clip_lo, clip_hi


# Shape=(z, y, x)
def sig_pixels_fn(image, thresholds, block_info):
    """Return mask of significant pixels.  Returned mask has False=keep."""
    rnd = block_info[0]['array-location'][0][0]
    chn = block_info[0]['array-location'][1][0]
    clip_lower, clip_upper = thresholds[rnd][chn]
    clip_mean = (clip_lower + clip_upper) / 2
    clip_half_width = (clip_upper - clip_lower) / 2
    sig_threshold = clip_mean + clip_half_width * SIGNAL_DETECT_SIGMA_MULTIPLIER
    return image > sig_threshold


# Shape=(z, y, x)
def signal_fn(image, thresholds, block_info):
    """Subtract estimated background from image."""
    rnd = block_info[0]['array-location'][0][0]
    chn = block_info[0]['array-location'][1][0]
    clip_lower, clip_upper = thresholds[rnd][chn]
    clip_mean = (clip_lower + clip_upper) / 2
    return image - clip_mean


# Shape=(round, z, y, x)  # NOTE: no channel
def final_mask_fn(signal, mask):
    """Update mask with stricter thresholds based on ghosting from previous round.  Returned mask has False=keep."""
    # Need to create a fresh mask because the loop reads previous mask
    final_mask = np.zeros_like(mask)
    final_mask[0] = mask[0]
    for rnd in range(1, signal.shape[0]):
        values = signal[rnd]
        prev_mask = mask[rnd - 1]
        nonzero = np.nonzero(prev_mask)
        if len(nonzero[0]
               ) > 0:  # nonzero is a tuple (of length prev_mask.shape) of arrays (each of length # nonzero entries)
            threshold = np.quantile(values[nonzero], 0.95)
            final_mask[rnd] = mask[rnd] & (signal[rnd] > threshold)
        else:
            final_mask[rnd] = mask[rnd]
    return final_mask


def calculate_stats(image, labels, mask):
    """Calculate statistics on labelled regions in parallel across image. Mask has False=keep."""
    dfs = []
    for rnd in range(image.shape[0]):
        for chn in range(image.shape[1]):
            args_list = list(
                zip(
                    image[rnd][chn].to_delayed().ravel(),
                    mask[rnd][chn].to_delayed().ravel(),
                    labels.to_delayed().ravel(),
                ))
            print('Adding tasks for round=%s, chn=%s: %s' % (rnd, chn, len(args_list)))
            results = [dask.delayed(analyze_fn)(*args, rnd, chn) for args in args_list]
            dfs.extend(results)
    return dfs


# Shape=(z, y, x)
def analyze_fn(image, mask, labels, rnd, chn):
    """Determine significant pixel counts and signal sum.  Mask has False=keep."""
    index = np.unique(labels)
    assert index[0] == 0  # We will always have background.  If not, then something prolly went wrong.
    index = index[1:]
    sig_pixels_count = ndimage.sum(np.where(mask, 0, 1), labels, index)
    #masked_signal = np.where(mask, image, 0)
    #channel_sum = ndimage.sum(masked_signal, labels, index)

    return pd.DataFrame({
        'round': rnd,
        'channel': chn,
        'label': index,
        'sig_pixels_count': sig_pixels_count,
        #   'signal_sum': channel_sum,
    })


# UTILITIES


def map_overlap_multi(func, *args, depth, boundary=None, trim=True, **kwargs):
    """Run map_overlap over multiple arrays with same depth."""
    arrs = [a for a in args if isinstance(a, da.Array)]

    overlap_arrs = []

    for arr_index, arr in enumerate(arrs):
        depth2 = da.overlap.coerce_depth(arr.ndim, depth)
        boundary2 = da.overlap.coerce_boundary(arr.ndim, boundary)

        for i in range(arr.ndim):
            if isinstance(depth2[i], tuple) and boundary2[i] != "none":
                raise NotImplementedError("Asymmetric overlap is currently only implemented "
                                          "for boundary='none', however boundary of array #{} for dimension "
                                          "{} is {}".format(arr_index, i, boundary2[i]))

        assert all(isinstance(c, int) for cc in arr.chunks for c in cc)
        expanded = da.overlap.overlap(arr, depth=depth2, boundary=boundary2)
        assert all(isinstance(c, int) for cc in expanded.chunks for c in cc)
        overlap_arrs.append(expanded)

    result = da.map_blocks(func, *overlap_arrs, **kwargs)
    assert all(isinstance(c, int) for cc in result.chunks for c in cc)
    if trim:
        return da.overlap.trim_internal(result, depth2, boundary2)
    return result


def create_shader(bound_list, dtype_name, colors, suffixes=None):
    """Create fragment shader code for rendering images in cloud viewer.

    See:
    https://github.com/google/neuroglancer/blob/master/src/neuroglancer/sliceview/image_layer_rendering.md
    """
    if not suffixes:
        suffixes = ['%s' % c for c in range(len(bound_list))]

    controls = []
    calculations = ['vec3 zeros = vec3(0., 0., 0.);']
    sums = []

    if dtype_name == 'float32':
        dsuffix = ''
    else:  # 'uint8', 'uint16', 'uint32', or 'uint64' are in structs with a .value member.
        dsuffix = '.value'

    # Length of the following is the shorter of bound_list and colors.
    for chan, (bounds, color, suffix) in enumerate(zip(bound_list, colors, suffixes)):
        lower, upper = bounds
        span = upper - lower

        # controls.extend([
        #     f'#uicontrol vec3 color{suffix} color(default="{color}")',
        #     f'#uicontrol float min{suffix} slider(default=100, min={lower}, max={upper}, step=5)',
        #     f'#uicontrol float max{suffix} slider(default=300, min={lower}, max={upper}, step=5)',
        # ])
        # calculations.extend([
        #     f'float norm{suffix} = (float(getDataValue({chan}){dsuffix}) - min{suffix}) / (max{suffix} - min{suffix});',
        #     f'vec3 val{suffix} = color{suffix} * norm{suffix};', f'val{suffix} = max(val{suffix}, zeros);'
        # ])

        controls.extend([
            f'#uicontrol vec3 color{suffix} color(default="{color}")',
            f'#uicontrol float brightness{suffix} slider(default=-0.05, min=-1, max=1, step=0.05)',
            f'#uicontrol float contrast{suffix} slider(default=3.5, min=-5, max=5, step=0.1)',
        ])
        calculations.extend([
            f'float norm{suffix} = (float(getDataValue({chan}){dsuffix}) - {lower:.2f}) / {span:.2f};',
            f'vec3 val{suffix} = color{suffix} * (norm{suffix} + brightness{suffix}) * exp(contrast{suffix});',
            f'val{suffix} = max(val{suffix}, zeros);'
        ])

        sums.append(f'val{suffix}')

    controls = '\n'.join(controls)
    calculations = '\n  '.join(calculations)
    sums = ' + '.join(sums)

    return f"""
{controls}

void main() {{
  {calculations}
  emitRGB({sums});
}}
"""


if __name__ == '__main__':
    main()
