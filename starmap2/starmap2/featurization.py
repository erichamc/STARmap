"""Algorithm for detecting dots (features) in microscopy image stacks."""

import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
import pandas as pd
from scipy import stats
import trackpy as tp


def extract_features(data, rnd_base, xy_depth=10, minmass=100, crop=(1, 3, 3)):
    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)

    data = data.rechunk({0: -1, 1: -1, 2: -1})

    depth = {3: xy_depth, 4: xy_depth}
    boundary = {3: 'reflect', 4: 'reflect'}
    data_overlapping_chunks = da.overlap.overlap(data, depth=depth, boundary=boundary)

    dfs = []
    for block in data_overlapping_chunks.to_delayed().ravel():
        offsets = np.array(block.key[1:]) * np.array(data.chunksize)
        df_block = dask.delayed(extract_features_block)(block, rnd_base, offsets, xy_depth, minmass, crop)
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

    return dd.from_delayed(dfs, meta=df_meta)


def extract_features_block(data, rnd_base, offsets, xy_depth, minmass, crop=(1, 3, 3), clipping_bound=4):

    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)
    if offsets[0] != 0 or offsets[1] != 0:
        raise ValueError('Feature extraction cannot have offsets in round or channel.  Offsets: %s' % str(offsets))
    if len(crop) != 3:
        raise ValueError('Crop needs to be length 3.  It is: %s' % str(crop))

    # We use NaN to indicate pixels near the edges that may have been shifted in by registration.
    # TODO: Either use masking or trimming to better deal handle bad pixels.
    data = np.nan_to_num(data)

    df_features = tp.batch(
        data[rnd_base],
        diameter=(3, 5, 5),
        minmass=minmass,
        processes=1,  # Default is 1, but adding it so it is explicitly clear: must be single-threaded for dask.
        separation=(2, 4, 4),
        engine='numba',
        characterize=False,  # Characterization is time-intensive (I think)
    )
    df_features = df_features[~df_features.mass.isnull()]

    # Only take spots that are within our non-overlapping regions
    ylim = data.shape[3] - xy_depth
    xlim = data.shape[4] - xy_depth
    df_features = df_features[(xy_depth < df_features.y) & (df_features.y < ylim) & (xy_depth < df_features.x) &
                              (df_features.x < xlim)]

    # Set index and column names to be descriptive.
    df_features.index.name = 'feature'
    df_features = df_features.rename(columns={'frame': 'chn_detected'})

    # Need to update column types in case this is an empty dataframe, which trackpy returns with `object` type columns.
    if df_features.shape[0] == 0:
        df_features = df_features.astype({'x': np.float64, 'y': np.float64, 'z': np.float64, 'mass': np.float64})

    # Calculate mean and variance for each round and channel combination.
    bg_mean = np.zeros(data.shape[:2], dtype=np.float64)
    bg_var = np.zeros(data.shape[:2], dtype=np.float64)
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
    crop = np.array(crop).astype(np.int)
    for row in df_features.itertuples():
        center = np.array([row.z, row.y, row.x]).astype(np.int)
        start = center - crop // 2
        end = start + crop

        flux_list_row = [row.Index]
        for rnd in range(data.shape[0]):
            for chn in range(data.shape[1]):
                if np.isnan(bg_mean[rnd, chn]) or np.isnan(bg_var[rnd, chn]):
                    feature_flux = np.nan
                    feature_bg_var = np.nan
                else:
                    feature_pixels = data[rnd, chn, start[0]:end[0], start[1]:end[1], start[2]:end[2]]
                    feature_pixels = feature_pixels[feature_pixels != 0]
                    num_pixels = len(feature_pixels)
                    if num_pixels > 0:
                        feature_flux = feature_pixels.sum().astype(np.float64) - num_pixels * bg_mean[rnd, chn]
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

    # Add in the zyx offsets of this chunk, as well as removing overlap depth.
    if offsets is not None:
        df_features['z'] += offsets[2]
        df_features['y'] += offsets[3] - xy_depth
        df_features['x'] += offsets[4] - xy_depth

    # Combine detection and flux information for final output.
    return pd.concat([df_features, df_flux], axis='columns')
