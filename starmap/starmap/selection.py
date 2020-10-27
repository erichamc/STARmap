"""Utilities for selecting subsets of data."""


def sel_coord(data, coord, value):
    """Select by single coord value from a xr.DataArray.  Dimensions of size 1 are not squeezed.

    This does not (yet) support non-full-rank subset selection on a multi-dimensional coordinate.
    """
    coord_where = data[coord].where(data[coord] == value, drop=True)
    indexer = {d: coord_where[d] for d in data[coord].dims}
    return data.sel(indexer)
