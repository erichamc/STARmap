"""Stitching library."""

import dask.array as da


def stitch_dataset_adjacent(data_dct, layout):
    return {
        rnd: da.block([[[data_rnd[fov] for fov in row] for row in col] for col in layout])
        for rnd, data_rnd in data_dct.items()
    }
