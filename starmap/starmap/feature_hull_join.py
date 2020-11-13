"""Method to match points to convex hulls."""
import geopandas as gp
import pandas as pd
from shapely.geometry import MultiPoint, Point


def sjoin(df_coords, df_hulls):
    """Spatial join of points and convex hulls to find the cell id for each feature id.

    The hull is recomputed from the points lists of df_hulls.

    Parameters
    ----------
    df_coords : pd.DataFrame
        Feature coordinates in columns `coords_cols`
    df_hulls : pd.DataFrame
        Collection of convex hulls, each given as a list of np.array in column `hulls_col`

    Returns
    -------
    df_join : pd.DataFrame
        Collection of features found within a hull.  Index is a subset of the df_coords index.
        Column name is the df_hulls index name.
    """
    pnts_name = 'pnts'
    poly_name = 'poly'

    # Convert x,y,z coordinats into shapely Points.
    data_pnts = map(Point, df_coords[['x', 'y', 'z']].to_numpy())
    df_pnts = gp.GeoSeries(data_pnts, index=df_coords.index)
    df_pnts = df_pnts.to_frame(pnts_name).set_geometry(pnts_name)

    # Convert the convex hulls points into a shapely Polygon.
    data_poly = df_hulls['convex_hull'].apply(MultiPoint)
    df_poly = gp.GeoSeries(data_poly, index=df_hulls.index)
    df_poly = df_poly.convex_hull.to_frame(poly_name).set_geometry(poly_name)

    # Spatial join using GeoPandas.
    df_join = gp.sjoin(df_pnts, df_poly)
    # The column 'index_right' is the hull id.  Not sure why sjoin drops the original name.
    df_join = df_join.rename({'index_right': df_poly.index.name}, axis='columns')

    # Convert back to pandas DataFrame.
    return pd.DataFrame(df_join.drop(columns=pnts_name))
