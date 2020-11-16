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
        query = (self.models.StitchRound & self.key)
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
        query = (self.models.RegisterShiftRound & self.key)
        if rounds is not None:
            query &= dj.AndList([{'acquisition_round': r} for r in rounds])

        kind_map = {'3d': 'register_shift_round_path', 'zmax': 'register_shift_round_z_path'}
        if kind not in kind_map:
            raise ValueError('Unrecognized value of kind: %s.  Expected in: %s' % (kind, kind_map.keys()))

        column = kind_map[kind]
        paths = query.fetch(column, order_by='acquisition_round')
        return storage.read_rounds(paths)

    def feature_coords(self):
        """Returns dask.DataFrame of all feature coordinates.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, chn_detected
        """
        path = (self.models.Featurize & self.key).fetch1('featurize_coords_path')
        return storage.read_df(path)

    def feature_signal(self):
        """Returns dask.DataFrame of feature signals for every round and channel.

        Warning: multi-index columns may be in a random order

        Returns
        -------
        dd: dask.DataFrame
            Index: feature, round, channel  (perhaps out of order)
            Column: signal
        """
        path = (self.models.Featurize & self.key).fetch1('featurize_signal_path')
        return storage.read_df(path)

    def dot_calls(self):
        """Returns dask.DataFrame of dot calls and confidences.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns:
                barcode: string of integers, one per round
                confidence: list of confidences, one per round
                nbad: number of low confidence base calls
                gene: name of gene corresponding to barcode
        """
        path = (self.models.DotCalling & self.key).fetch1('dot_calling_calls_path')
        return storage.read_df(path)
