"""Simple API for common data access operations."""
import datajoint as dj

from starmap import pipeline
from starmap import storage


class DataApi:
    """Methods for accessing StarMap Data for a given processing run."""
    def __init__(self, acquisition_name, spec_name, models=None):
        """Construct an api object for a processing run with a database.

        A processing run consists of a particular acquisition paired with a pipeline specification.

        Parameters
        ----------
        acquisition_name: str
            Name of the acquisition to request data for
        spec_name: str
            Name of pipeline specification to request data for.
        models: object with DataJoint stage models as attributes (often a pipeline.Pipeline)
            References to database tables contain pipeline metadata
        """
        self.models = models if models is not None else pipeline.get_models()
        self.key = {'acquisition_name': acquisition_name, 'specification_params_name': spec_name}

    def stitched_data(self, rounds=None):
        """Returns stitched, but unaligned data.

        Parameters
        ----------
        rounds: optional list of int
            Restrict the returned data to a subset of rounds

        Returns
        -------
        data: xarray.DataArray with shape (rounds, channels, z, y, x)
            Data with each round stitched, but not aligned.
        """
        query = (self.models.StitchRound * self.models.Specification & self.key)
        if rounds is not None:
            query &= dj.AndList([{'acquisition_round': r} for r in rounds])
        paths = query.fetch('stitch_round_path', order_by='acquisition_round')
        return storage.read_rounds(paths)

    def registered_data(self, rounds=None, kind='3d'):
        """Returns aligned data as a lazy xarray.DataArray with shape (rounds, channels, z, y, x).

        Parameters
        ----------
        rounds: optional list of int
            Restrict the returned data to a subset of rounds
        kind: str
            Kind of data to return.  Use 'zmax' to return a maximum intensity projection along the z-axis

        Returns
        -------
        data: xarray.DataArray with shape (rounds, channels, z, y, x) with len(z) = 1
            Data registered across all rounds.
        """
        query = (self.models.RegisterShiftRound * self.models.Specification & self.key)
        if rounds is not None:
            query &= dj.AndList([{'acquisition_round': r} for r in rounds])

        kind_map = {'3d': 'register_shift_round_path', 'zmax': 'register_shift_round_z_path'}
        if kind not in kind_map:
            raise ValueError('Unrecognized value of kind: %s.  Expected in: %s' % (kind, kind_map.keys()))

        column = kind_map[kind]
        paths = query.fetch(column, order_by='acquisition_round')
        return storage.read_rounds(paths)

    def dot_details(self):
        """Returns dask.DataFrame with per-feature information.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, chn_detected, barcode, confidence, nbad, gene
        """
        path = (self.models.Featurize * self.models.Specification & self.key).fetch1('featurize_coords_path')
        return storage.read_df(path)

    def dot_signals(self):
        """Returns dask.DataFrame of feature signals for every round and channel.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        path = (self.models.Featurize * self.models.Specification & self.key).fetch1('featurize_signal_path')
        return storage.read_df(path)

    def cells(self):
        """Returns dask.DataFrame of convex_hulls of cells.

        Returns
        -------
        dd: dask.DataFrame
            Index: hull_id
            Column: hull (list of coordinates)
        """
        path = (self.models.ConvexHull * self.models.Specification & self.key).fetch1('convex_hull_path')
        return storage.read_df(path)

    def dot_cell_join(self):
        """Returns dask.DataFrame of dot to cell mapping.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Column: hull_id
        """
        path = (self.models.FeatureSegementJoin * self.models.Specification
                & self.key).fetch1('feature_segment_join_path')
        return storage.read_df(path)

    def stain_details(self):
        """Returns dask.DataFrame of details for stain measurements.

        Returns
        -------
        dd: dask.DataFrame
            Index: kind, label
            Columns: count, sum, com_0, com_1, com_2
        """
        path = (self.models.Analyze * self.models.Specification & self.key).fetch1('analyze_stats_path')
        return storage.read_df(path)

    def stain_signals(self):
        """Returns dask.DataFrame of details for stain measurements.

        Returns
        -------
        dd: dask.DataFrame
            Index: kind, label
            Columns: round, channel, sum, encoding
        """
        path = (self.models.Analyze * self.models.Specification & self.key).fetch1('analyze_signal_path')
        return storage.read_df(path)
