from numpy import np
import pandas as pd
from skimage import draw


def top_genes(data, df, num=10):
    gene_numbers = {}
    for i, g in enumerate(df.gene.unique()):
        if g != 'Invalid':
            gene_numbers[g] = i
    df['gene_layer'] = df['gene'].transform(lambda x: gene_numbers.get(x))
    top_genes = df['gene'].value_counts()[:num]
   
    overlay_rgb = (255*data / data.max()).astype(np.uint8)
    overlay_rgb = np.stack((overlay_rgb,)*3, axis=-1)

    gene_overlay_map = {}
    for gene, unused_count in top_genes.iteritems():
        overlay = overlay_rgb.copy()
        for row in df[df.gene == gene].itertuples():
            rr, cc = draw.circle(row.y, row.x, 3, shape=overlay.shape)
            overlay[rr, cc] = (255,0,0)
        gene_overlay_map[gene] = overlay

    return overlay_rgb, gene_overlay_map