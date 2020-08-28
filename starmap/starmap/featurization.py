"""Algorithm for detecting dots (features) in microscopy image stacks."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import stats
import trackpy as tp


# TODO: Make minmass a per-channel quantitiy.
def extract_features(data, featurize_round_base, featurize_depth, featurize_minmass, featurize_diameter,
                     featurize_separation, featurize_crop):
    """Perform dot-finding on a StarMap dataset.

    Parameters
    ----------
    data : xarray.DataArray with shape (rounds, channels, z, y, x)
        Data array to extract dot information from.
    featurize_round_base : int
        The round to do the initial dot detection on.  Almost always round 0, which has the best SNR.
    featurize_depth : 3-tuple of int
        Overlap region between chunks used in parallel processing.  Need to catch full flux of dots near
        chunk boundaries.
    featurize_minmass : int
        Minimum "mass" (intensity) of dots.  Depends a lot on the SNR, so is channel dependent.  Should be
        set in a range to eliminate a lot of noise, but not to high to cut into signal.
    featurize_diameter : 3-tuple of int
        Approximate size of the dots to detect.
    featurize_separation : 3-tuple of int
        Minimum separation required between neighboring dots.
    featurize_crop : 3-tuple of int
        Size of region to crop when measuring signal.  Should be odd integers.
    """
    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)

    data = data.chunk({'round': -1, 'channel': -1, 'z': -1})

    assert data.dims == ('round', 'channel', 'z', 'y', 'x')
    depth = (0, 0) + featurize_depth
    data_arr = da.asarray(data)
    data_overlapping_chunks = da.overlap.overlap(data_arr, depth=depth, boundary='reflect')

    dfs = []
    for block in data_overlapping_chunks.to_delayed().ravel():
        offsets = np.array(block.key[1:]) * np.array(data_arr.chunksize)
        df_block = dask.delayed(extract_features_block)(block,
                                                        featurize_round_base,
                                                        offsets,
                                                        depth=depth,
                                                        minmass=featurize_minmass,
                                                        diameter=featurize_diameter,
                                                        separation=featurize_separation,
                                                        crop=featurize_crop)
        dfs.append(df_block)

    # All computation is delayed, so downstream comptutions need to know the format of the data.  If the meta
    # information is not specified, a single computation will be done (which could be expensive) at this point
    # to infer the metadata.
    # This empty dataframe has the index, column, and type information we expect in the computation.
    columns = ['z', 'y', 'x', 'mass', 'chn_detected']
    for rnd in range(data.shape[0]):
        for chn in range(data.shape[1]):
            for suffix in ['signal', 'variance']:
                columns.append(f'R{rnd}_C{chn}_{suffix}')

    # The dtypes are float64, except for a small number of columns
    df_meta = pd.DataFrame(columns=columns, dtype=np.float64)
    df_meta = df_meta.astype({'chn_detected': np.int64})
    df_meta.index.name = 'feature'

    result = dd.from_delayed(dfs, meta=df_meta)
    result.name = 'features'
    return result


def extract_features_block(data, rnd_base, offsets, depth, minmass, diameter, separation, crop, clipping_bound=4):
    """Run dot-find algorithm on a small chunk of data.
    Args:
      data: Chunk of data with dimensions (round, channel, z, y, x)
      rnd_base: The round to do the initial dot detection on.  Almost always round 0, which has the best SNR.
      offsets: The coordinate offsets of this chunk within the full dataset.  (Not including overlap regions.)
      depth: Overlap region between chunks used in parallel processing.  Does not return dots in overlap area.
      minmass: Minimum "mass" (intensity) of dots.  Depends a lot on the SNR, so is channel dependent.  Should be
               set in a range to eliminate a lot of noise, but not to high to cut into signal.
      diameter: Approximate size of the dots to detect.
      separation: Minimum separation required between neighboring dots.
      crop: Size of region to crop when measuring signal.  Should be odd integers.
      clipping_bound: Number of sigma to use for background estimate with sigma_clipping.
    """
    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)
    if offsets[0] != 0 or offsets[1] != 0:
        raise ValueError('Feature extraction cannot have offsets in round or channel.  Offsets: %s' % str(offsets))
    if len(crop) != 3:
        raise ValueError('Crop needs to be length 3.  It is: %s' % str(crop))

    offsets_zyx = np.asarray(offsets[2:])
    depth_zyx = np.asarray(depth[2:])
    shape_zyx = np.asarray(data.shape[2:])
    crop_zyx = np.asarray(crop)

    # We use NaN to indicate pixels near the edges that may have been shifted in by registration.
    # TODO: Either use masking or trimming to better deal handle bad pixels.
    data = np.nan_to_num(data)

    df_features = tp.batch(
        data[rnd_base],
        diameter=diameter,
        minmass=minmass,
        processes=1,  # Default is 1, but adding it so it is explicitly clear: must be single-threaded for dask.
        separation=separation,
        engine='numba',
        characterize=False,  # Characterization is time-intensive (I think)
    )

    # The trackpy algorithm has a duplicate "frame" column on occasion, likely when the dataframe is empty.
    # Remove all but the first.exists
    frame_dups = [i for i, e in enumerate(df_features.columns) if e == 'frame']
    if len(frame_dups) > 1:
        keep = list(range(len(df_features.columns)))
        for frame_dup in frame_dups[1:]:
            keep.remove(frame_dup)
        df_features = df_features.iloc[:, keep]

    # Need to update column types in case this is an empty dataframe, which trackpy returns with `object` type columns.
    if df_features.shape[0] == 0:
        df_features = df_features.astype({'x': np.float64, 'y': np.float64, 'z': np.float64, 'mass': np.float64})
        df_features = df_features.astype({'frame': np.int64})

    # Set index and column names to be descriptive.
    df_features.index.name = 'feature'
    df_features = df_features.rename(columns={'frame': 'chn_detected'})

    # Remove data with null mass
    df_features = df_features[~df_features.mass.isnull()]

    # Only take spots that are within our non-overlapping regions
    df_coords = df_features[['z', 'y', 'x']]
    keep = (df_coords >= depth_zyx) & (df_coords < (shape_zyx - depth_zyx))
    df_features = df_features[keep.all(axis=1)]

    # Calculate mean and variance for each round and channel combination.
    bg_mean = np.zeros(data.shape[:2])
    bg_var = np.zeros(data.shape[:2])
    columns = ['feature']  # Columns for dataframe below
    for rnd in range(data.shape[0]):
        for chn in range(data.shape[1]):
            pixels = data[rnd, chn].ravel()
            pixels = pixels[~np.isnan(pixels)]  # Get rid of zeros near edges
            if len(pixels) > 0:
                _, bg_low, bg_high = stats.sigmaclip(pixels, clipping_bound, clipping_bound)
                bg_mean[rnd, chn] = (bg_high + bg_low) / 2
                sigma_clip = (bg_high - bg_low) / (2 * clipping_bound)
                bg_var[rnd, chn] = sigma_clip**2
            else:
                bg_mean[rnd, chn] = np.nan
                bg_var[rnd, chn] = np.nan
            columns.append('R%d_C%d_signal' % (rnd, chn))
            columns.append('R%d_C%d_variance' % (rnd, chn))

    # Calculate the signal flux and background variance for each detection.
    # This creates a dataframe with signal and bg_var columns for each row x channel.
    flux_list = []
    for row in df_features.itertuples():
        center = np.asarray([row.z, row.y, row.x], dtype=np.int)
        start = center - crop_zyx // 2
        end = start + crop_zyx

        flux_list_row = [row.Index]
        for rnd in range(data.shape[0]):
            for chn in range(data.shape[1]):
                if np.isnan(bg_mean[rnd, chn]) or np.isnan(bg_var[rnd, chn]):
                    feature_flux = np.nan
                    feature_bg_var = np.nan
                else:
                    feature_pixels = data[rnd, chn, start[0]:end[0], start[1]:end[1], start[2]:end[2]]
                    feature_pixels = feature_pixels[~np.isnan(feature_pixels)]
                    num_pixels = len(feature_pixels)
                    if num_pixels > 0:
                        feature_flux = feature_pixels.sum() - num_pixels * bg_mean[rnd, chn]
                        feature_bg_var = num_pixels * bg_var[rnd, chn]
                    else:
                        feature_flux = np.nan
                        feature_bg_var = np.nan
                flux_list_row.extend([feature_flux, feature_bg_var])
        flux_list.append(flux_list_row)

    if flux_list:
        df_flux = pd.DataFrame(flux_list, columns=columns).set_index('feature')
    else:
        df_flux = pd.DataFrame(columns=columns, dtype=np.float64)
        df_flux = df_flux.astype({'feature': np.int64})
        df_flux = df_flux.set_index('feature')

    # Update from chunk coordinates to global coordinates.  Needs to happen at the end, after the
    # coordinates are used for measuring the dots.
    df_features.loc[:, ['z', 'y', 'x']] = df_features[['z', 'y', 'x']] + offsets_zyx - depth_zyx

    # Combine detection and flux information for final output.
    return pd.concat([df_features, df_flux], axis='columns')
