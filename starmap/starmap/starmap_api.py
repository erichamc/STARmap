"""Simple API for common data access operations."""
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
            The filepath of a zarr array object.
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
        data: dask array with dims: channels, z, y, x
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
            The filepath of a zarr array object.
        """
        kind_map = {
            "3d": "register_full_round_path",
            "zmax": "register_full_round_z_path",
        }
        try:
            column = kind_map[kind]
        except KeyError as err:
            raise ValueError(
                "Unrecognized value of kind: %s.  Expected in: %s"
                % (kind, kind_map.keys())
            ) from err

        query = (
            self.models.RegisterFullRound * self.models.Specification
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
        data: dask array with dims: channels, z, y, x
            Data registered across all rounds.
        """
        path = self.registered_path(rnd, kind=kind)
        return storage.read_array(path)

    def nucleus_segmentation_data(self):
        """Returns 3-d array of labels corresponding to nuclear segmentation.

        Returns
        -------
        data: dask array with dims: z, y, x
            Integer array with nucleus segmentation labels, using 0 for background.
        """
        query = self.models.NucleusSegment * self.models.Specification & self.key
        path = query.fetch1("nucleus_segment_path")
        return storage.read_array(path)

    def cell_segmentation_data(self, expanded=True):
        """Returns 3-d array of labels corresponding to cell segmentation.

        Returns
        -------
        data: dask array with dims: z, y, x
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

    def dot_info(self):
        """Returns details about detected features.

        Returns
        -------
        ddf_coords: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, round_detected, channel_detected, barcode, confidence, nbad, gene
        df_signal: pd.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        query = self.models.Featurize * self.models.Specification & self.key
        coords_path, signal_path, df_gene_path, df_barcode_path = query.fetch1(
            "featurize_coords_path",
            "featurize_signal_path",
            "featurize_gene_path",
            "featurize_barcode_path",
        )

        ddf_coords = storage.read_df(coords_path)
        ddf_signal = storage.read_df(signal_path)
        ddf_gene = storage.read_df(df_gene_path)
        ddf_barcode = storage.read_df(df_barcode_path)

        return ddf_coords, ddf_signal, ddf_gene, ddf_barcode

    def dot_cell_join(self):
        """Returns the dot to cell mapping.

        Returns
        -------
        ddf_cell_join: dask.DataFrame
            Index: feature
            Column: hull_id
        """
        query = self.models.FeatureSegmentJoin * self.models.Specification & self.key
        path_cell_join = query.fetch1("feature_segment_join_path")
        return storage.read_df(path_cell_join)

    def hulls(self):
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

    def segment_metadata(self):
        """Returns coordinates sizes of segments.

        Returns
        -------
        ddf_metadata: dask.DataFrame
            Index: --unused--
            Columns: segment, kind, count, com_0, com_1, com_2
        """
        query = self.models.Analyze * self.models.Specification & self.key
        path = query.fetch1("analyze_com_path")
        return storage.read_df(path)

    def segment_signal(self):
        """Returns summed signal of segments.

        Returns
        -------
        ddf_signal: dask.DataFrame
            Index: --unused--
            Columns: segment, round, kind, channel, sum
        """
        query = self.models.Analyze * self.models.Specification & self.key
        path = query.fetch1("analyze_signal_path")
        return storage.read_df(path)

    def sparse_dot_info(self):
        """Returns details about sparse features.

        Returns
        -------
        ddf_coords: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, round_detected, channel_detected
        df_signal: pd.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        query = self.models.FeaturizeSparse * self.models.Specification & self.key
        ddf_coords_path, ddf_signal_path = query.fetch1(
            "featurize_sparse_coords_path", "featurize_sparse_signal_path"
        )

        ddf_coords = storage.read_df(ddf_coords_path)
        ddf_signal = storage.read_df(ddf_signal_path)

        return ddf_coords, ddf_signal

    def sparse_dot_cell_join(self):
        """Returns sparse dot to cell mapping.

        Returns
        -------
        ddf_cell_join: dask.DataFrame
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
        query = self.models.CorrectCarryOver * self.models.Specification & self.key
        return query.fetch1("correct_carry_over_matrix")

    def stain_signals_corrected(self):
        query = self.models.CorrectCarryOver * self.models.Specification & self.key
        series_bytes = query.fetch1("correct_carry_over_signal")
        return storage.bytes_to_pd(series_bytes)
