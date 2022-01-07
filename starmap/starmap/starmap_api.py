"""Simple API for common data access operations."""
import datajoint as dj

from starmap import pipeline, storage


class BadOrMissingDataError(Exception):
    """Requested data not found."""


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

    def acquisition_metadata(self, rnd=0):
        """Return the metadata for one round of the acquisition.  Typically, all rounds are identical.

        Parameters
        ----------
        rnd: int
            Round to return data for.

        Returns
        -------
        metadata : dict
        """
        query = (
            self.models.AcquisitionRoundMetadata & self.key & {"acquisition_round": rnd}
        )
        return query.fetch1()

    def encodings(self):
        """The fluorophore and encoding for each round, channel combination.

        Returns
        -------
        df : pd.DataFrame
            index: round, channel
            columns: flurophore, encoding
        """
        query = self.models.Acquisition.AcquisitionChannel & self.key
        df = query.fetch(format="frame")
        df = df.droplevel("acquisition_name")
        df.index.rename(["round", "channel"], inplace=True)
        df.rename(columns={"acquisition_channel_encoding": "encoding"}, inplace=True)
        return df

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

    def stitched_dask(self, rnd):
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

    def registered_dask(self, rnd, kind="3d"):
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

    def nucleus_segmentation_dask(self):
        """Returns 3-d array of labels corresponding to nuclear segmentation.

        Returns
        -------
        data: dask array with dims: z, y, x
            Integer array with nucleus segmentation labels, using 0 for background.
        """
        query = self.models.NucleusSegment * self.models.Specification & self.key
        path = query.fetch1("nucleus_segment_path")
        return storage.read_array(path)

    def cell_segmentation_dask(self, expanded=True):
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

    def dot_metadata(self):
        """Returns dot coordinates and size."""
        return self._dot_helper("coords")

    def dot_signal(self):
        """Returns dot signals."""
        return self._dot_helper("signal")

    def dot_gene_call(self):
        """Returns dot gene calls."""
        return self._dot_helper("gene")

    def dot_barcode(self):
        """Returns dot barcodes."""
        return self._dot_helper("barcode")

    def _dot_helper(self, kind):
        """Helper function for return dots."""
        query = self.models.Featurize * self.models.Specification & self.key
        try:
            path = query.fetch1(f"featurize_{kind}_path")
        except dj.DataJointError as err:
            raise BadOrMissingDataError(f"Dot dataframe missing: {kind}") from err
        return storage.read_df(path).compute()

    def dot_cell_join(self):
        """Returns the dot to cell mapping.

        Returns
        -------
        ddf_cell_join: dask.DataFrame
            Index: feature
            Column: hull_id
        """
        query = self.models.FeatureSegmentJoin * self.models.Specification & self.key
        df_bytes = query.fetch1("feature_segment_join")
        return storage.bytes_to_pd(df_bytes)

    def hulls(self):
        """Returns dask.DataFrame of convex_hulls of cells.

        Returns
        -------
        dd: dask.DataFrame
            Index: hull_id
            Column: hull (list of coordinates)
        """
        query = self.models.ConvexHull * self.models.Specification & self.key
        path = query.fetch1("convex_hull_path")
        return storage.read_df(path).compute()

    def segment_metadata(self):
        """Returns coordinates sizes of segments.

        Returns
        -------
        ddf_segment_metadata: dask.DataFrame
            Index: --unused--
            Columns: segment, kind, count, com_0, com_1, com_2
        """
        query = self.models.Analyze * self.models.Specification & self.key
        df_bytes = query.fetch1("analyze_com")
        return storage.bytes_to_pd(df_bytes)

    def segment_signal(self):
        """Returns summed signal of segments.

        Returns
        -------
        df_segment_signal: pd.DataFrame
            Index: kind, round, channel, segment
            Columns: sum, fluorophore, encoding
        """
        query = self.models.Analyze * self.models.Specification & self.key
        df_bytes = query.fetch1("analyze_signal")
        df = storage.bytes_to_pd(df_bytes).to_frame()
        df_encodings = self.encodings()
        return df.join(df_encodings, on=["round", "channel"])

    def sparse_dot_metadata(self):
        """Returns sparse dot locations.

        Returns
        -------
        ddf_sparse_dot_metadata: dask.DataFrame
            Index: feature
            Columns: z, y, x, mass, round_detected, channel_detected
        """
        query = self.models.FeaturizeSparse * self.models.Specification & self.key
        path = query.fetch1("featurize_sparse_coords_path")
        return storage.read_df(path).compute()

    def sparse_dot_signal(self):
        """Returns sparse dot signal.

        Returns
        -------
        ddf_sparse_dot_signal: pd.DataFrame
            Index: feature
            Columns: round, channel, signal
        """
        query = self.models.FeaturizeSparse * self.models.Specification & self.key
        path = query.fetch1("featurize_sparse_signal_path")
        return storage.read_df(path).compute()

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
        df_bytes = query.fetch1("feature_sparse_segment_join")
        return storage.bytes_to_pd(df_bytes)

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

    def segment_signal_corrected(self):
        """Returns the carry-over corrected signal of segments.

        Returns
        -------
        df_segment_signal_corrected: pd.DataFrame
            Index: kind, round, channel, segment
            Columns: sum, fluorophore, encoding
        """
        query = self.models.CorrectCarryOver * self.models.Specification & self.key
        series_bytes = query.fetch1("correct_carry_over_signal")
        df = storage.bytes_to_pd(series_bytes).to_frame()
        df_encodings = self.encodings()
        return df.join(df_encodings, on=["round", "channel"])

    def dump_cell_data(self, filename=None, format="fixed", save_hulls=False):
        """Creates hdf file with cell metadata, signal, and convex hulls.

        Parameters
        ----------
        filename: str or pathlib.Path
            Name of output file.  If not specified, then: {acq}__{spec}_cells_{format}.hdf

        format: str or None
            Data format within hdf5.  Either "fixed" or "table".  See pandas.DataFrame.to_hdf.

        save_hulls: bool
            If True, hdf5 also includes the convex hull information for each cell.  Can be large.

        Returns
        -------
        None
        """
        if filename is None:
            acq = self.key["acquisition_name"]
            spec = self.key["specification_params_name"]
            filename = f"{acq}__{spec}_cells_{format}.hdf"

        df_metadata = self.segment_metadata()
        df_metadata.loc["cell"].to_hdf(filename, "segment_metadata", format=format)

        df_signal = self.segment_signal_corrected()
        df_signal.loc["cell"].to_hdf(filename, "segment_signal", format=format)

        if save_hulls:
            df_hulls = self.hulls()
            # Only fixed format (which uses pickle) works for hulls
            df_hulls.to_hdf(filename, "hulls", format="fixed")

    def dump_dot_data(self, filename=None, format="fixed"):
        """Creates hdf file with dot metadata, signal, barcode, gene calls, and cell location.

        Parameters
        ----------
        filename: str or pathlib.Path
            Name of output file.  If not specified, then: {acq}__{spec}_cells_{format}.hdf

        format: str or None
            Data format within hdf5.  Either "fixed" or "table".  See pandas.DataFrame.to_hdf.

        Returns
        -------
        None
        """
        if filename is None:
            acq = self.key["acquisition_name"]
            spec = self.key["specification_params_name"]
            filename = f"{acq}__{spec}_dots_{format}.hdf"

        data = [
            ("dot_metadata", self.dot_metadata()),
            ("dot_signal", self.dot_signal()),
            ("dot_gene_call", self.dot_gene_call()),
            ("dot_barcode", self.dot_barcode()),
            ("dot_cell_join", self.dot_cell_join()),
        ]
        for name, df in data:
            df.to_hdf(filename, name, format=format)
