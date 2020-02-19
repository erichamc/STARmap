"""Stitching library."""

import dask.array as da


def stitch_dataset_adjacent(data_dct, layout):
    data_adjacent_dct = {}
    for rnd, data_rnd in data_dct.items():
        data_adjacent_dct[rnd] = da.block([[[data_rnd[fov] for fov in row] for row in col] for col in layout])
    return data_adjacent_dct
