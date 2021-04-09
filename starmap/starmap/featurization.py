"""Algorithm for detecting dots (features) in microscopy image stacks."""
import itertools
import logging

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
import trackpy as tp

tp.quiet()
logger = logging.getLogger(__name__)


# TODO: Make minmass a per-channel quantitiy.
def extract_features_arr(arr,
                         minmass,
                         diameter_nm,
                         separation_nm,
                         crop_nm,
                         barcode_map=None,
                         confidence_threshold=None):
    """Perform dot-finding on a StarMap dataset.

    Parameters
    ----------
    arr : xarray.DataArray with shape (rounds, channels, z, y, x)
        Data array to extract dot information from.
    minmass : int
        Minimum "mass" (intensity) of dots.  Depends a lot on the SNR, so is channel dependent.  Should be
        set in a range to eliminate a lot of noise, but not to high to cut into signal.
    diameter_nm : int
        Approximate size of the dots to detect.
    separation_nm : int
        Minimum separation required between neighboring dots.
    crop_nm : int
        Size of region to crop when measuring signal.
    barcode_map : dict of str->str
        Mapping from barcode string (e.g. '043423') to gene name.  Note that an empty dictionary and a None
        value are semantically different:
        - A None value means it is not a combinatoric dataset and featurization should run on all rounds.
        - An empty dictionary means to run initial-round dot-finding only (the same as a non-empty dictionary), but
          the gene calls will be empty.  This is used for single-round dot-finding testing.
    confidence_threshold:
        Minimum confidence to declare a barcode valid
    """
    if arr.dims != ('round', 'channel', 'z', 'y', 'x'):
        raise ValueError('Feature extraction needs dims=(round, channel, z, y, x).  Data has dims=%s' % (arr.dims, ))
    arr = arr.chunk({'round': -1, 'channel': -1})
    if not da.core._check_regular_chunks(arr.chunks):  # pylint: disable=protected-access
        raise ValueError('Irregular chunking not supported, please call `.rechunk(...)` first.')

    to_odd_int = lambda v: int(np.ceil(v) // 2 * 2 + 1)

    resolution_zyx = np.array(arr.attrs['resolution'])

    diameter = tuple(to_odd_int(v) for v in (diameter_nm / resolution_zyx))
    # Default smoothing is 1 pixel and diameter must be an odd integer larger than that.
    diameter = tuple(max(d, 3) for d in diameter)
    separation = tuple(separation_nm / resolution_zyx)
    crop = tuple(to_odd_int(v) for v in (crop_nm / resolution_zyx))

    depth = (0, 0) + tuple(np.max([diameter, crop], axis=0))
    data_overlapping_chunks = da.overlap.overlap(arr.data, depth=depth, boundary='reflect')

    # We drop in dask arrays, which do not have the original coordinates.  Need to map round and channel
    # indices back to original values.
    # TODO: Stay within xarray so that coordinates are carried along.
    round_map = dict(enumerate(arr['round'].values))
    channel_map = dict(enumerate(arr['channel'].values))

    if barcode_map is not None:
        barcode_dtype = create_barcode_dtype(len(arr['round']), arr['channel'].values)
        gene_dtype = pd.CategoricalDtype(barcode_map.values())
    else:
        barcode_dtype = None
        gene_dtype = None

    df_coords_list = []
    df_signal_list = []

    for block_idx, block in enumerate(data_overlapping_chunks.to_delayed().ravel()):
        offsets = np.array(block.key[1:]) * np.array(arr.data.chunksize)
        df_coords_block, df_signal_block = dask.delayed(extract_features_block,
                                                        nout=2)(block,
                                                                block_idx=block_idx,
                                                                offsets=offsets,
                                                                depth=depth,
                                                                minmass=minmass,
                                                                diameter=diameter,
                                                                separation=separation,
                                                                crop=crop,
                                                                round_map=round_map,
                                                                channel_map=channel_map,
                                                                barcode_map=barcode_map,
                                                                confidence_threshold=confidence_threshold,
                                                                barcode_dtype=barcode_dtype,
                                                                gene_dtype=gene_dtype)
        df_coords_list.append(df_coords_block)
        df_signal_list.append(df_signal_block)

    # All computation is delayed, so downstream comptutions need to know the format of the data.  If the meta
    # information is not specified, a single computation will be done (which could be expensive) at this point
    # to infer the metadata.

    df_coords_meta = create_empty_calls(barcode_dtype, gene_dtype)
    df_coords = dd.from_delayed(df_coords_list, meta=df_coords_meta)
    df_coords.name = 'coords'

    df_signal_meta = create_empty_signal()
    df_signal = dd.from_delayed(df_signal_list, meta=df_signal_meta)
    df_signal.name = 'signal'

    df_coords.attrs = arr.attrs
    df_signal.attrs = arr.attrs

    return df_coords, df_signal


def extract_features_block(data,
                           block_idx,
                           offsets,
                           depth,
                           minmass,
                           diameter,
                           separation,
                           crop,
                           round_map=None,
                           channel_map=None,
                           barcode_map=None,
                           confidence_threshold=None,
                           barcode_dtype=None,
                           gene_dtype=None):
    """Run dot-find algorithm on a small chunk of data.

    Parameters
    ----------
    data: 5-d np.array
        Chunk of data with dimensions (round, channel, z, y, x)
    block_idx : int
        Index of block used for making unique feature labels across all blocks.
    offsets : 5-d ndarray
        The coordinate offsets of this chunk within the full dataset.  (Not including overlap regions.)
    depth : 5-tuple of integers
        Overlap region between chunks used in parallel processing.  Dots in overlap are not returned.
    minmass : float
        Minimum "mass" (intensity) of dots.  Depends a lot on the SNR, so is channel dependent.  Should be
        set in a range to eliminate a lot of noise, but not to high to cut into signal.
    diameter : 3-tuple of int
        Approximate size of the dots to detect.
    separation : 3-tuple of int
        Minimum separation required between neighboring dots.
    crop : 3-tuple of int
        Size of region to crop when measuring signal.  Should be odd integers.
    channel_map : dict of int->int
        Mapping from 0-indexed channel to real channel number
    barcode_map : dict of str->str
        Mapping from barcode string (e.g. '043423') to gene name.  Note that an empty dictionary and a None
        value are semantically different:
        - A None value means it is not a combinatoric dataset and featurization should run on all rounds.
        - An empty dictionary means to run initial-round dot-finding only (the same as a non-empty dictionary), but
          the gene calls will be empty.  This is used for single-round dot-finding testing.
    confidence_threshold:
        Minimum confidence to declare a barcode valid
    barcode_dtype:
        Categorical dtype for barcodes
    gene_dtype:
        Categorical dtype for barcodes
    """
    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)
    if offsets[0] != 0 or offsets[1] != 0:
        raise ValueError('Feature extraction cannot have offsets in round or channel.  Offsets: %s' % str(offsets))
    if len(crop) != 3:
        raise ValueError('Crop needs to be length 3.  It is: %s' % str(crop))

    if round_map is None:
        round_map = {}
    if channel_map is None:
        channel_map = {}

    offsets_zyx = np.asarray(offsets[2:])
    depth_zyx = np.asarray(depth[2:])
    shape_zyx = np.asarray(data.shape[2:])
    crop_zyx = np.asarray(crop)

    # We use NaN to indicate pixels near the edges that may have been shifted in by registration.
    # TODO: Either use masking or trimming to better deal handle bad pixels.
    data = np.nan_to_num(data)

    # TODO: Remove hardcoded values.
    shape = (data.shape[1], ) + (1, ) * (data.ndim - 2)
    bg_subtraction = np.array([35, 100, 100, 0, 100], dtype=data.dtype)[:data.shape[1]]
    bg_subtraction = bg_subtraction.reshape(shape)

    df_coords = []

    # The presence of barcode_map indicates we should only use dot-finding on the first round with
    # high SNR.  Otherwise, find dots on all rounds.
    rounds_to_detect = [0] if barcode_map is not None else range(data.shape[0])
    for rnd in rounds_to_detect:
        data_rnd = data[rnd]
        data_rnd = np.where(data_rnd > bg_subtraction, data_rnd - bg_subtraction, 0)
        try:
            df_coords_rnd = tp.batch(
                data_rnd,
                diameter=diameter,
                minmass=minmass,
                processes=1,  # Default is 1, but adding it so it is explicitly clear: must be single-threaded for dask.
                separation=separation,
                engine='numba',
                characterize=False,  # Characterization is time-intensive (I think)
            )
            df_coords_rnd = remove_dup_frame_column(df_coords_rnd)
            df_coords_rnd.insert(len(df_coords_rnd.columns) - 1, 'round_detected', round_map.get(rnd, rnd))
            df_coords_rnd = df_coords_rnd.rename(columns={'frame': 'channel_detected'})
            if channel_map:
                cmap = lambda x: channel_map.get(x, x)
                df_coords_rnd.loc[:, 'channel_detected'] = df_coords_rnd['channel_detected'].map(cmap)
            df_coords.append(df_coords_rnd)
        except ValueError as err:
            raise ValueError('Bad parameters: diameter=%s, minmass=%s, separation=%s' %
                             (diameter, minmass, separation)) from err

    df_coords = pd.concat(df_coords)
    logger.info('Detected raw number of dots: %s', df_coords.shape[0])

    # Remove data with null mass
    df_coords = df_coords.dropna()
    logger.info('Detected non-NA number of dots: %s', df_coords.shape[0])

    # Only take spots that are within our non-overlapping regions
    df_zyx = df_coords[['z', 'y', 'x']]
    keep = (df_zyx >= depth_zyx) & (df_zyx < (shape_zyx - depth_zyx))
    df_coords = df_coords[keep.all(axis=1)]
    logger.info('Detected in-bounds number of dots: %s', df_coords.shape[0])

    if df_coords.shape[0] == 0:
        return create_empty_calls(barcode_dtype, gene_dtype), create_empty_signal()

    if df_coords.shape[0] >= (1 << 32):
        raise ValueError('Not allowed more than 2^32 features per chunk -- labels will overlap')

    df_coords = df_coords.sort_values(['z', 'y', 'x']).reset_index(drop=True)
    df_coords.index.name = 'feature'
    if block_idx > 0:
        df_coords.index += (block_idx << 32)

    signal_data = []
    call_data = []

    indices = df_coords.index.values
    centers = df_coords[['z', 'y', 'x']].values

    for index, center in zip(indices, centers):
        center = np.asarray(center, dtype=np.int64)
        start = center - crop_zyx // 2
        end = start + crop_zyx

        feature_pixels = data[:, :, start[0]:end[0], start[1]:end[1], start[2]:end[2]]
        if np.isnan(feature_pixels).any():
            continue

        signal = np.sum(feature_pixels, axis=(2, 3, 4))

        for rnd in range(signal.shape[0]):
            for chn in range(signal.shape[1]):
                signal_data.append([index, round_map.get(rnd, rnd), channel_map.get(chn, chn), signal[rnd, chn]])

        if barcode_map is None:
            continue

        barcode = []
        confidence = np.empty(signal.shape[0], np.float32)
        for rnd in range(signal.shape[0]):
            chan_max_idx, confidence_rnd = calc_confidence(signal[rnd])
            chan_max = channel_map.get(chan_max_idx, chan_max_idx)
            barcode.append(str(chan_max))
            confidence[rnd] = confidence_rnd

        nbad = np.count_nonzero(confidence < confidence_threshold)

        barcode = ''.join(barcode)
        gene = barcode_map.get(barcode)

        call_data.append([barcode, confidence, nbad, gene])

    if barcode_map is not None:
        df_calls = pd.DataFrame(call_data, columns=['barcode', 'confidence', 'nbad', 'gene'], index=df_coords.index)
        df_coords = df_coords.join(df_calls)

    # If barcode_map is None, so are barcode_dtype and gene_dtype.
    df_coords = df_coords.astype(dict(calls_dtypes(barcode_dtype, gene_dtype)))

    # Update from chunk coordinates to global coordinates.  Needs to happen at the end, after the
    # coordinates are used for measuring the dots.
    df_coords.loc[:, ['z', 'y', 'x']] = df_coords[['z', 'y', 'x']] + offsets_zyx - depth_zyx

    if not signal_data:
        return df_coords, create_empty_signal()

    df_signal = pd.DataFrame(signal_data, columns=['feature', 'round', 'channel', 'signal'])
    df_signal = df_signal.astype(dict(signal_dtypes()))
    df_signal = df_signal.set_index('feature')
    return df_coords, df_signal


def remove_dup_frame_column(frame):
    # The trackpy algorithm has a duplicate "frame" column on occasion, likely when the dataframe is empty.
    # Remove all but the first.
    frame_dups = [i for i, e in enumerate(frame.columns) if e == 'frame']
    if len(frame_dups) > 1:
        keep = list(range(len(frame.columns)))
        for frame_dup in frame_dups[1:]:
            keep.remove(frame_dup)
        return frame.iloc[:, keep]
    return frame


def calc_confidence(signal):
    """Calculate max channel and confidence of a set of signals.

    Return max_channel='N' if all signals are zero.

    chastity = (max - lowest) / ((max - lowest) + (second - lowest))
    confidence = -10 * log10(1 - chastity)
    """
    signal_sorted = signal.copy()
    chan_max_idx = sort_and_max_idx(signal_sorted)

    signal_sorted -= signal_sorted[-1]  # All signals >= 0
    if signal_sorted[0] == 0:  # All zeros
        return 'N', -1  # Marked bad
    if signal_sorted[1] == 0:
        return chan_max_idx, np.inf
    chastity = signal_sorted[0] / (signal_sorted[0] + signal_sorted[1])
    confidence = -10 * np.log10(1 - chastity)
    return chan_max_idx, confidence


def sort_and_max_idx(values):
    if values.size == 4:
        return sort_and_max_idx_4(values)
    argmax = np.argmax(values)
    values[::-1].sort()  # Sort descending.  Yes, this is unintuitive because [::-1] provides a 'view'
    return argmax


def sort_and_max_idx_4(values):
    """Sort network for size-4 list.  Faster than using typical sorting.

    Speeds up round calling by 2x.
    """
    indices = np.array([0, 1, 2, 3])
    if values[0] < values[1]:
        values[[0, 1]] = values[[1, 0]]
        indices[[0, 1]] = indices[[1, 0]]
    if values[2] < values[3]:
        values[[2, 3]] = values[[3, 2]]
        indices[[2, 3]] = indices[[3, 2]]
    if values[0] < values[2]:
        values[[0, 2]] = values[[2, 0]]
        indices[[0, 2]] = indices[[2, 0]]
    if values[1] < values[3]:
        values[[1, 3]] = values[[3, 1]]
    if values[1] < values[2]:
        values[[1, 2]] = values[[2, 1]]
    return indices[0]


def signal_dtypes():
    return [('round', np.int8), ('channel', np.int8), ('signal', np.float64)]


def calls_dtypes(barcode_dtype, gene_dtype):
    dtypes = [('z', np.float64), ('y', np.float64), ('x', np.float64), ('mass', np.float64),
              ('round_detected', np.int8), ('channel_detected', np.int8)]
    if barcode_dtype and gene_dtype:
        dtypes.extend([('barcode', barcode_dtype), ('confidence', object), ('nbad', np.int8), ('gene', gene_dtype)])
    return dtypes


def create_empty_signal():
    return dd.utils.make_meta(signal_dtypes(), ('feature', np.int64))


def create_empty_calls(barcode_dtype, gene_dtype):
    return dd.utils.make_meta(calls_dtypes(barcode_dtype, gene_dtype), ('feature', np.int64))


def create_barcode_dtype(num_rounds, channel_list):
    channel_str = ''.join(str(c) for c in channel_list)
    codes = itertools.product(channel_str, repeat=num_rounds)
    codes = [''.join(c) for c in codes]
    return pd.CategoricalDtype(codes)
