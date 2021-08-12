"""Helper script fo analyzing differences in segmentation testdata."""
import pathlib

import matplotlib.pyplot as plt
import matplotlib
import tifffile

from random import random


orig = pathlib.Path("testdata.orig")
new = pathlib.Path("testdata")

orig_files = list(orig.iterdir())

nrows = len(orig_files) * 3
ncols = 3
fig, axes = plt.subplots(
    nrows=nrows, ncols=ncols, sharex=True, sharey=True, figsize=(5 * ncols, 5 * nrows)
)

colors = [(1, 1, 1)] + [(random(), random(), random()) for i in range(255)]
cmap_rnd = matplotlib.colors.LinearSegmentedColormap.from_list("new_map", colors, N=256)

for idx, orig_fname in enumerate(orig_files):
    new_fname = new / orig_fname.name
    orig_data = tifffile.imread(orig_fname).squeeze()
    new_data = tifffile.imread(new_fname).squeeze()

    z_shape = orig_data.shape[0]
    for z_idx, z in enumerate([z_shape // 4, z_shape // 2, 3 * z_shape // 4]):
        ax_idx = 3 * idx + z_idx
        axes[ax_idx][0].set_title(f"{orig_files[idx]}, {z}")
        cmap = None if str(orig_fname).find("input") >= 0 else cmap_rnd
        axes[ax_idx][0].imshow(orig_data[z], cmap=cmap)
        axes[ax_idx][1].imshow(new_data[z], cmap=cmap)
        axes[ax_idx][2].imshow(new_data[z] - orig_data[z], cmap=cmap)

outfile = "/tmp/segmentation_testdata_diff.png"
print("output is in ", outfile)
fig.savefig(outfile)
