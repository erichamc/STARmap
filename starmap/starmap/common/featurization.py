import logging

import pandas as pd
from scipy import stats
import trackpy as tp


def featurize(data_reg, gene_to_barcode, chn_to_dibase):
    df_features = extract_features(data_reg)
    df_intensity = get_intensity(data_reg, df_features)
    chns_to_gene = load_codebook(gene_to_barcode, chn_to_dibase, reverse=True)
    df_genes = get_genes(df_intensity, chns_to_gene)
    return df_intensity, pd.concat([df_features, df_genes], axis=1)


def extract_features(data):
    logging.info('Extracting features')
    # Extract from round 0.  Extract each channel individually to avoid overcrowding.
    # TODO: parameterize
    df_features = tp.batch(data[0],
                           diameter=(3, 5, 5),
                           processes='auto',
                           minmass=None,
                           separation=(2, 4, 4),
                           engine='numba')
    logging.info('  Total features: %s', len(df_features.index))
    if not len(df_features.index):
        raise RuntimeError('Feature extraction failed')
    df_features = df_features[~df_features.raw_mass.isnull()]
    logging.info('  Non-null features: %s', len(df_features.index))
    df_features.index.name = 'feature'
    df_features = df_features.rename(columns={'frame': 'chn_detected'})

    # Remove noise: sigma-clip to find the noise pile-up, and consider signal if mass is
    # greater than N sigma.
    def sigmaclip(df):
        # TODO: parameterize
        unused_clipped, unused_lo, hi = stats.sigmaclip(df.mass, low=4, high=4)
        return df[df.mass > hi]

    df_features = df_features.groupby('chn_detected', group_keys=False).apply(sigmaclip)
    logging.info('  Estimated signal features: %s', len(df_features.index))
    return df_features


def get_intensity(data, df_features):
    logging.info('Extracting dot intensities')
    data_list = []
    num_features = len(df_features.index)
    for i, row in enumerate(df_features.itertuples()):
        if i and i % 100 == 0:
            logging.info('  feature %05d of %05d', i, num_features)
        z, y, x = int(row.z), int(row.y), int(row.x)
        # Get intensity from a 1x3x3 section
        zyx_slices = (slice(z, z + 1), slice(y - 1, y + 2), slice(x - 1, x + 2))
        for rnd in range(data.shape[0]):
            for chn in range(data.shape[1]):
                region = data[rnd][chn][zyx_slices]
                intensity = region.sum()
                data_list.append((row.Index, rnd, chn, intensity))
    df = pd.DataFrame(data_list, columns=('feature', 'rnd', 'chn', 'intensity'))
    return df


def load_codebook(gene_to_barcode, chn_to_dibase, reverse=False):
    logging.info('Creating barcode to gene mappings')
    dibase_to_chn = {dibase: str(chn) for chn, dibase_list in chn_to_dibase.items() for dibase in dibase_list}
    chns_to_gene = {}
    for gene, barcode in gene_to_barcode:
        if reverse:
            barcode = barcode[::-1]
        chns = ''.join(dibase_to_chn[barcode[i:i + 2]] for i in range(len(barcode) - 1))
        if chns in chns_to_gene:  # Catch an error in the upstream barcoding.
            orig_gene = chns_to_gene[chns]
            raise RuntimeError(f'Attemped to overwite existing channel-set {chns}->{orig_gene} with gene {gene}')
        chns_to_gene[chns] = gene
    return chns_to_gene


def get_genes(df_intensity, chns_to_gene):
    logging.info('Converting intensities to genes')
    # Get the max-channel in each round for a particular feature.
    rnd_max = df_intensity.groupby(['feature', 'rnd'])['intensity'].transform(max)
    idx = (rnd_max == df_intensity['intensity'])
    df_channels = df_intensity[idx]

    # When multiple channels have the same intensity, keep the first one.
    df_channels = df_channels.drop_duplicates(subset=['feature', 'rnd', 'intensity'], keep='first')

    def process_channels(df):
        channels = df.sort_values('rnd')['chn']  # Take channels in order of round
        chns = ''.join(str(c) for c in channels)
        gene = chns_to_gene.get(chns, 'Invalid')
        return pd.Series({'chns': chns, 'gene': gene})

    return df_channels.groupby(['feature']).apply(process_channels)
