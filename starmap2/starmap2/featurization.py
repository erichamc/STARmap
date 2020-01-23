import dask
import dask.array as da
import dask.dataframe as dd
import numpy as np
from scipy import stats
import trackpy as tp

# def featurize(data_reg, gene_to_barcode, chn_to_dibase):
#     df_features = extract_features(data_reg)
#     df_intensity = get_intensity(data_reg, df_features)
#     chns_to_gene = load_codebook(gene_to_barcode, chn_to_dibase, reverse=True)
#     df_genes = get_genes(df_intensity, chns_to_gene)
#     return df_intensity, pd.concat([df_features, df_genes], axis=1)


def extract_features(data, rnd_base, xy_chunk=512, xy_depth=10):
    if data.ndim != 5:
        raise ValueError('Feature extraction works with 5-d data (round, channel, z, y, x).  Data has shape %s' %
                         data.shape)

    data_rechunk = data.rechunk((-1, -1, -1, xy_chunk, xy_chunk))
    data_overlapping_chunks = da.overlap.overlap(data_rechunk, depth={3: xy_depth, 4: xy_depth}, boundary={2: 0, 3: 0})

    dfs = []
    for block in data_overlapping_chunks.to_delayed().ravel():
        offsets = np.array(block.key[1:]) * np.array(data.chunksize)
        df_block = dask.delayed(extract_features_block)(block, rnd_base, offsets)
        dfs.append(df_block)
    return dd.from_delayed(dfs)


def extract_features_block(data, rnd_base, offsets, clipping_bound=4):
    if data.dtype != np.uint16:
        raise ValueError('Feature extraction only works on uint16 images.  Data is %s' % data.dtype)
    if offsets[0] != 0 or offsets[1] != 0:
        raise ValueError('Feature extraction cannot have offsets in round or channel.  Offsets: %s' % str(offsets))

    df_features = tp.batch(
        data[rnd_base],
        diameter=(3, 5, 5),
        processes=1,  # Default is 1, but adding it so it is explicitly clear: must be single-threaded for our dask usage.
        minmass=None,
        separation=(2, 4, 4),
        engine='numba',
        characterize=False,  # Characterization is time-intensive (I think)
    )
    df_features = df_features[~df_features.mass.isnull()]

    # Need to update column types in case this is an empty dataframe, which trackpy returns with `object` type columns.
    df_features = df_features.astype({'x': np.float64, 'y': np.float64, 'z': np.float64, 'mass': np.float64})
    df_features.rename(columns={'frame': 'chn_detected'})

    # Mean/variance for each round/channel
    bg_mean = np.zeros(data.shape[:2])
    bg_var = np.zeros(data.shape[:2])

    for rnd in range(data.shape[0]):
        for chn in range(data.shape[1]):
            _, bg_low, bg_high = stats.sigmaclip(data[rnd, chn], clipping_bound, clipping_bound)
            bg_mean[rnd, chn] = (bg_high + bg_low) / 2
            sigma_clip = (bg_high - bg_low) / (2 * clipping_bound)
            bg_var[rnd, chn] = sigma_clip**2

    for row in df_features.itertuples():
        z, y, x = int(row.z), int(row.y), int(row.x)
        # Get intensity from a 1x3x3 section
        signal = data[:, :, z:z + 1, y - 1:y + 2, x - 1:x + 2].sum(axis=(2, 3, 4))
        signal -= 9 * bg_mean
        signal_sigma = 9 * var_clip

    df = pd.DataFrame(data_list, columns=None)
    return df

    if offsets is not None:
        df_features['chn_detected'] = offsets[0]
        df_features['z'] += offsets[1]
        df_features['y'] += offsets[2]
        df_features['x'] += offsets[3]

    return df_features


# def get_intensity(data, df_features):
#     logging.info('Extracting dot intensities')
#     data_list = []
#     num_features = len(df_features.index)
#     for i, row in enumerate(df_features.itertuples()):
#         if i and i % 100 == 0:
#             logging.info('  feature %05d of %05d', i, num_features)
#         z, y, x = int(row.z), int(row.y), int(row.x)
#         # Get intensity from a 1x3x3 section
#         zyx_slices = (slice(z, z + 1), slice(y - 1, y + 2), slice(x - 1, x + 2))
#         for rnd in range(data.shape[0]):
#             for chn in range(data.shape[1]):
#                 region = data[rnd][chn][zyx_slices]
#                 intensity = region.sum()
#                 data_list.append((row.Index, rnd, chn, intensity))
#     df = pd.DataFrame(data_list, columns=('feature', 'rnd', 'chn', 'intensity'))
#     return df

# def load_codebook(gene_to_barcode, chn_to_dibase, reverse=False):
#     logging.info('Creating barcode to gene mappings')
#     dibase_to_chn = {dibase: str(chn) for chn, dibase_list in chn_to_dibase.items() for dibase in dibase_list}
#     chns_to_gene = {}
#     for gene, barcode in gene_to_barcode:
#         if reverse:
#             barcode = barcode[::-1]
#         chns = ''.join(dibase_to_chn[barcode[i:i + 2]] for i in range(len(barcode) - 1))
#         if chns in chns_to_gene:  # Catch an error in the upstream barcoding.
#             orig_gene = chns_to_gene[chns]
#             raise RuntimeError(f'Attemped to overwite existing channel-set {chns}->{orig_gene} with gene {gene}')
#         chns_to_gene[chns] = gene
#     return chns_to_gene

# def get_genes(df_intensity, chns_to_gene):
#     logging.info('Converting intensities to genes')
#     # Get the max-channel in each round for a particular feature.
#     rnd_max = df_intensity.groupby(['feature', 'rnd'])['intensity'].transform(max)
#     idx = (rnd_max == df_intensity['intensity'])
#     df_channels = df_intensity[idx]

#     # When multiple channels have the same intensity, keep the first one.
#     df_channels = df_channels.drop_duplicates(subset=['feature', 'rnd', 'intensity'], keep='first')

#     def process_channels(df):
#         channels = df.sort_values('rnd')['chn']  # Take channels in order of round
#         chns = ''.join(str(c) for c in channels)
#         gene = chns_to_gene.get(chns, 'Invalid')
#         return pd.Series({'chns': chns, 'gene': gene})

#     return df_channels.groupby(['feature']).apply(process_channels)
