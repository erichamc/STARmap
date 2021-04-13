"""Simple API for common data access operations."""
import xarray as xr

from starmap import pipeline, storage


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
        self.key = {
            "acquisition_name": acquisition_name,
            "specification_params_name": spec_name,
        }
        self.models = models if models is not None else pipeline.get_models()

    def metadata(self):
        """Return the metadata for one round of the acquisition.  Typically, all rounds are identical.

        Parameters
        ----------
        rnd: int
            Round to return data for.

        Returns
        -------
        metadata : dict
            Key-value pairing of

        """
        fields = [
            f"acquisition_round_{suffix}"
            for suffix in (
                "stitch_params",
                "resolution",
                "shape",
                "num_channels",
                "dtype",
            )
        ]
        query = self.models.AcquisitionRoundMetadata & self.key
        return query.fetch(*fields, as_dict=True)[0]

    def stitched_path(self, rnd):
        """Return path to stitched, but unregistered data.

        Parameters
        ----------
        rnd: int
            The round for which to return data.

        Returns
        -------
        path: str
            The filepath of a xarray.DataArray object.
        """
        query = (
            self.models.StitchRound * self.models.Specification
            & self.key
            & {"acquisition_round": rnd}
        )
        return query.fetch1("stitch_round_path")

    def stitched_data(self, rnd):
        """Returns stitched, but unaligned data.

        Parameters
        ----------
        rnd: int
            The round for which to return data.

        Returns
        -------
        data: xarray.DataArray with shape (rounds, channels, z, y, x)
            Data with each round stitched, but not aligned.
        """
        path = self.stitched_path(rnd)
        return storage.read_array(path)

    def registered_path(self, rnd, kind="3d"):
        """Return path to stitched, but unregistered data.

        Parameters
        ----------
        rnd: int
            The round for which to return data.

        Returns
        -------
         path: str
            The filepath of a xarray.DataArray object.
        """
        kind_map = {
            "3d": "register_shift_round_path",
            "zmax": "register_shift_round_z_path",
        }
        try:
            column = kind_map[kind]
        except KeyError as err:
            raise ValueError(
                "Unrecognized value of kind: %s.  Expected in: %s"
                % (kind, kind_map.keys())
            ) from err

        query = (
            self.models.RegisterShiftRound * self.models.Specification
            & self.key
            & {"acquisition_round": rnd}
        )
        return query.fetch1(column)

    def registered_data(self, rnd, kind="3d"):
        """Returns aligned data.

        Parameters
        ----------
        rnd: int
            The round for which to return data.
        kind: str
            Kind of data to return.  Use 'zmax' to return a maximum intensity projection along the z-axis

        Returns
        -------
        data: xarray.DataArray with shape (channels, z, y, x)
            Data registered across all rounds.
        """
        path = self.registered_path(rnd, kind=kind)
        return storage.read_array(path)

    def nucleus_segmentation_data(self):
        """Returns 3-d array of labels corresponding to nuclear segmentation.

        Returns
        -------
        data: xarray.DataArray with shape (z, y, x)
            Integer array with nucleus segmentation labels, using 0 for background.
        """
        query = self.models.NucleusSegment * self.models.Specification & self.key
        path = query.fetch1("nucleus_segment_path")
        return storage.read_array(path)

    def cell_segmentation_data(self, expanded=True):
        """Returns 3-d array of labels corresponding to cell segmentation.

        Returns
        -------
        data: xarray.DataArray with shape (z, y, x)
            Integer array with cell segmentation labels, using 0 for background.
        """
        if expanded:
            model = self.models.CellExpand
            column = "cell_expand_path"
        else:
            model = self.models.CellSegment
            column = "cell_segment_path"

        query = model * self.models.Specification & self.key
        path = query.fetch1(column)
        return storage.read_array(path)

    def dot_details(self):
        """Returns dask.DataFrame with per-feature information.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, round_detected, channel_detected, barcode, confidence, nbad, gene
        """
        path = (self.models.Featurize * self.models.Specification & self.key).fetch1(
            "featurize_coords_path"
        )
        return storage.read_df(path)

    def dot_signals(self):
        """Returns dask.DataFrame of feature signals for every round and channel.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        path = (self.models.Featurize * self.models.Specification & self.key).fetch1(
            "featurize_signal_path"
        )
        return storage.read_df(path)

    def cells(self):
        """Returns dask.DataFrame of convex_hulls of cells.

        Returns
        -------
        dd: dask.DataFrame
            Index: hull_id
            Column: hull (list of coordinates)
        """
        path = (self.models.ConvexHull * self.models.Specification & self.key).fetch1(
            "convex_hull_path"
        )
        return storage.read_df(path)

    def dot_cell_join(self):
        """Returns dask.DataFrame of dot to cell mapping.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Column: hull_id
        """
        path = (
            self.models.FeatureSegmentJoin * self.models.Specification & self.key
        ).fetch1("feature_segment_join_path")
        return storage.read_df(path)

    def stain_details(self):
        """Returns dask.DataFrame of details for stain measurements.

        Returns
        -------
        dd: dask.DataFrame
            Index: kind, label
            Columns: count, sum, com_0, com_1, com_2
        """
        path = (self.models.Analyze * self.models.Specification & self.key).fetch1(
            "analyze_stats_path"
        )
        return storage.read_df(path)

    def stain_signals(self):
        """Returns dask.DataFrame of details for stain measurements.

        Returns
        -------
        dd: dask.DataFrame
            Index: kind, label
            Columns: round, channel, sum, encoding
        """
        path = (self.models.Analyze * self.models.Specification & self.key).fetch1(
            "analyze_signal_path"
        )
        return storage.read_df(path)

    def sparse_dots_coords(self):
        """Returns dask.DataFrame of coordinates for sparse features.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, round_detected, channel_detected
        """
        query = self.models.FeaturizeSparse * self.models.Specification & self.key
        path = query.fetch1("featurize_sparse_coords_path")
        return storage.read_df(path)

    def sparse_dots_signals(self):
        """Returns dask.DataFrame of per-round per-channel signal intensities for sparse features.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        query = self.models.FeaturizeSparse * self.models.Specification & self.key
        path = query.fetch1("featurize_sparse_signal_path")
        return storage.read_df(path)

    def sparse_dots_cell_join(self):
        """Returns dask.DataFrame of cell segment ids for sparse feature ids.

        Returns
        -------
        dd: dask.DataFrame
            Index: feature
            Columns: segment_id
        """
        query = (
            self.models.FeatureSparseSegmentJoin * self.models.Specification & self.key
        )
        path = query.fetch1("feature_sparse_segment_join_path")
        return storage.read_df(path)

    def carry_over(self):
        """Returns pandas.DataFrame with per-round per-channel carry over fractions in subsequent rounds.

        Returns
        -------
        df: pandas.DataFrame
            Index: round_detected, channel_detected, round, channel
            Columns: num, median, mad
        """
        frame_bytes = (
            self.models.AnalyzeCarryOver * self.models.Specification & self.key
        ).fetch1("analyze_carry_over")
        return storage.bytes_to_pd(frame_bytes)

    def carry_over_per_channel(self):
        """Returns pandas.DataFrame with carry over fractions on a per-channel basis.

        Returns
        -------
        df: pandas.DataFrame
            Index: channel_detected, channel
            Columns: num, median, mad
        """
        frame_bytes = (
            self.models.AnalyzeCarryOver * self.models.Specification & self.key
        ).fetch1("analyze_carry_over_per_channel")
        return storage.bytes_to_pd(frame_bytes)

    def carry_over_dots(self):
        """Returns pandas.DataFrame containing data on dots used for analysis.

        Returns
        -------
        df: pandas.DataFrame
            Index: feature
            Columns: round_detected, channel_detected, segment_id, signal, round, channel,
                     signal_detected, signal_norm, quantile
        """
        frame_bytes = (
            self.models.AnalyzeCarryOver * self.models.Specification & self.key
        ).fetch1("analyze_carry_over_filtered")
        return storage.bytes_to_pd(frame_bytes)

    def carry_over_matrix(self):
        dct = (
            self.models.CorrectCarryOver * self.models.Specification & self.key
        ).fetch1("correct_carry_over_matrix")
        return xr.DataArray.from_dict(dct)

    def stain_signals_corrected(self):
        query = self.models.CorrectCarryOver * self.models.Specification & self.key
        series_bytes = query.fetch1("correct_carry_over_signal")
        return storage.bytes_to_pd(series_bytes)
