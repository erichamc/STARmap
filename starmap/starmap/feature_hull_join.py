"""Method to match points to convex hulls."""
import dask
import dask.dataframe as dd
import geopandas as gp
import numpy as np
import pandas as pd
from shapely.geometry import MultiPoint, Point


def dd_sjoin(ddf_coords, ddf_hulls):
    """Wrapper for running `sjoin` on dask dataframes.

    Simply reads full dataframes into memory so spatial join is fast.  Should be OK as
    data sizes are typically O(1 GB) so far.
    """
    delayed = dask.delayed(sjoin)(ddf_coords, ddf_hulls)
    meta = dd.utils.make_meta([('hull_id', np.int64)], index=pd.Index([], dtype=np.int64, name='feature'))
    return dd.from_delayed(delayed, meta=meta)


def sjoin(df_coords, df_hulls):
    """Spatial join of points and convex hulls to find the cell id for each feature id.

    A convex hull projection is created in each pair of dimensions, and a dot is joined
    to a cell if it appears in all 3 projections.

    Parameters
    ----------
    df_coords : pd.DataFrame
        Feature coordinates in columns "x", "y", "z"
    df_hulls : pd.DataFrame
        Collection of convex hulls, each given as a list of np.array in column "hull"

    Returns
    -------
    df_join : pd.DataFrame
        Collection of features found within a hull.  Index is a subset of the df_coords index.
        Column name is the df_hulls index name.
    """
    combos = [
        (np.array([1, 2]), ['y', 'x']),  # Do yx first, as it will form the smallest join.
        (np.array([0, 1]), ['z', 'y']),
        (np.array([0, 2]), ['z', 'x']),
    ]
    df_join_full = None
    for idx, (idx_arr, coords) in enumerate(combos):
        df_join = sjoin2d(df_coords, df_hulls, idx_arr, coords)

        if df_join_full is None:
            df_join_full = df_join
        else:
            df_join_full = df_join_full.join(df_join, how='inner')

        if idx < len(combos) - 1:
            features = df_join.index.get_level_values('feature')
            hull_ids = df_join.index.get_level_values('hull_id')
            df_coords = df_coords[df_coords.index.isin(features)]
            df_hulls = df_hulls[df_hulls.index.isin(hull_ids)]

    return df_join_full.reset_index('hull_id')


def sjoin2d(df_coords, df_hulls, idx_arr, coords):
    pnts_name = 'pnts'
    poly_name = 'poly'

    # Convert x,y,z coordinates into shapely Points.
    data_pnts = map(Point, df_coords[coords].to_numpy())
    df_pnts = gp.GeoSeries(data_pnts, index=df_coords.index)
    df_pnts = df_pnts.to_frame(pnts_name).set_geometry(pnts_name)

    # Convert the convex hulls points into a shapely Polygon.
    def multi_point(hull):
        return MultiPoint([p[idx_arr] for p in hull])

    data_poly = df_hulls['hull'].apply(multi_point)
    df_poly = gp.GeoSeries(data_poly, index=df_hulls.index)
    df_poly = df_poly.convex_hull.to_frame(poly_name).set_geometry(poly_name)

    # Spatial join using GeoPandas.
    df_join = gp.sjoin(df_pnts, df_poly)
    # The column 'index_right' is the hull id.  Not sure why sjoin drops the original name.
    df_join = df_join.rename({'index_right': df_poly.index.name}, axis='columns')
    df_join.set_index(df_poly.index.name, append=True, inplace=True)

    # Convert back to pandas DataFrame.
    return pd.DataFrame(df_join.drop(columns=pnts_name))
