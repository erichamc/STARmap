"""Datajoint pipeline schema for starmap pipeline."""
import logging
import os
from datetime import datetime

import dask
import numpy as np
import xarray as xr

from starmap import io, storage, utils
from starmap.storage import raw_data

from . import pipeline_utils

logger = logging.getLogger(__name__)


class PipelineError(Exception):
    pass


def get_models(prefix=None):
    _, models = get_schema_and_models(prefix)
    return models


def get_schema_and_models(prefix=None):
    import datajoint as dj

    if prefix is None:
        prefix = os.environ["STARMAP_DB_PREFIX"]
    db_name = f"{prefix}_starmap"
    schema = dj.schema(db_name)

    class PathTableMixin:
        """Provides a `path` method for creating a method unique to a db key."""

        def proc_path(self, column, key):
            return self._path(column, key, "processing_dir")

        def viz_path(self, column, key):
            return self._path(column, key, "visualization_dir")

        def _path(self, column, key, metadata_name):
            """Given a key, provide a unique path based on the base directory, db and table."""
            query = Pipeline.Constants & {"name": metadata_name}
            try:
                basedir = query.fetch1("value")
            except dj.DataJointError as err:
                raise PipelineError(f"Missing {metadata_name} in Metadata tbl") from err

            primary_attrs = set(self.primary_key)
            try:
                primary_key = {a: key[a] for a in primary_attrs}
            except KeyError as err:
                raise PipelineError("key needs all primary attributes") from err

            key_hash = dj.hash.key_hash(primary_key)
            path_full = io.join(
                basedir, self.database, self.table_name, column, key_hash
            )
            key[column] = path_full
            return path_full

        def write_z_proj(self, arr_z, prefix, key):
            column_z = f"{prefix}_z_path"
            path_z = self.proc_path(column_z, key)
            task_z = storage.write_array(arr_z, path_z, overwrite=True)

            column_tiff = f"{prefix}_tiff_path"
            path_tiff = self.viz_path(column_tiff, key)
            # Make tiff filename readable, as they are often downloaded.
            path_tiff = pipeline_utils.make_readable_tiff_path(key, path_tiff)
            key[column_tiff] = path_tiff
            task_tiff = storage.write_imagej_tiff(
                arr_z, path_tiff, compression=("DEFLATE", 1)
            )
            return task_z, task_tiff

        def write_viz(self, arr, arr_z, prefix, key, layer_type):
            column = f"{prefix}_viz_path"
            path = self.viz_path(column, key)
            task = storage.write_cloud_volume(
                arr, path, layer_type=layer_type, overwrite=True
            )

            column_z = f"{prefix}_viz_z_path"
            path_z = self.viz_path(column_z, key)
            task_z = storage.write_cloud_volume(
                arr_z, path_z, layer_type=layer_type, overwrite=True
            )
            return task, task_z

    class Pipeline:
        @schema
        class Constants(dj.Lookup):
            definition = """
            name: varchar(32)
            ---
            value: varchar(2000)
            """

        @schema
        class DaskCluster(dj.Lookup):
            definition = """
            cluster_name: varchar(32)
            ---
            worker_cores: int
            reserved_cores: int
            worker_memory: int  # GB
            num_gpus: int
            affinity_label = NULL: varchar(30)
            min_workers: int
            max_workers: int
            dask_cluster_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class DaskClusterId(dj.Lookup):
            definition = """
            api_token_hash: char(32)
            -> DaskCluster
            ---
            cluster_id: char(64)
            dask_cluster_id_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class DaskClusterState(dj.Lookup):
            definition = """
            api_token_hash: char(32)
            -> DaskCluster
            ---
            desired_state: enum('RUN', 'PAUSE', 'RESTART', 'SHUTDOWN')
            dask_cluster_state_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class DaskClusterTableJoin(dj.Lookup):
            definition = """
            -> DaskCluster
            table_name: varchar(300)
            ---
            stitch_algorithm = NULL : varchar(30)
            dask_cluster_table_join_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class Fluorophore(dj.Lookup):
            definition = """
            fluorophore: varchar(30)
            """
            contents = [
                ["405"],
                ["488"],
                ["594"],
                ["647"],
                ["750"],
            ]

        @schema
        class ColorCorrectionVersion(dj.Lookup):
            definition = """
            color_correction_version: int
            ---
            description: varchar(200)
            """
            contents = [
                [
                    0,
                    "Measured by registering subchunks of rounds containing combinatorial dots",
                ]
            ]

        @schema
        class ColorCorrection(dj.Lookup):
            definition = """
            -> ColorCorrectionVersion
            -> Fluorophore
            ---
            zoom_xy: float
            """
            contents = [
                [0, "750", 1.01052],
                [0, "488", 1.00200],
                [0, "647", 1.00882],
                [0, "405", 1.00000],
                [0, "594", 1.00331],
            ]

        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(30)
            ---
            acquisition_done_file: varchar(2000)
            acquisition_done_file_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class Acquisition(dj.Computed):
            definition = """
            -> AcquisitionDoneFile
            ---
            acquisition_path: varchar(2000)
            acquisition_barcode_map = NULL: blob
            acquisition_ts = CURRENT_TIMESTAMP : timestamp
            """

            class AcquisitionRound(dj.Part):
                definition = """
                -> master
                acquisition_round: int
                ---
                acquisition_round_kind: varchar(200)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                -> Fluorophore
                acquisition_channel_encoding = NULL: varchar(200)
                """

                def encoding_coords(self, key):
                    fluorophore, encoding = (self & key).fetch(
                        "fluorophore",
                        "acquisition_channel_encoding",
                        order_by="acquisition_channel",
                    )
                    return {
                        "fluorophore": fluorophore.tolist(),
                        "encoding": encoding.tolist(),
                    }

            def make(self, key):
                pipeline_utils.add_acquisition(Pipeline, key)

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2000)
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class AcquisitionMetadata(dj.Computed):
            definition = """
            -> Acquisition
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class AcquisitionRoundMetadata(dj.Computed):
            definition = """
            -> AcquisitionMetadata
            -> AcquisitionRoundPrefix
            ---
            acquisition_round_stitch_params: blob
            acquisition_round_resolution: blob
            acquisition_round_shape: blob
            acquisition_round_num_channels: int
            acquisition_round_dtype: varchar(20)
            acquisition_round_fov_len: int
            acquisition_round_metadata_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                pipeline_utils.update_metadata_key(Pipeline, key)
                self.insert1(key)

        @schema
        class TiffStack(dj.Computed):
            definition = """
            -> AcquisitionRoundMetadataStart
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class TiffStackRound(dj.Computed, PathTableMixin):
            definition = """
            -> TiffStack
            -> AcquisitionRoundMetadata
            ---
            tiff_stack_round_begin_ts : timestamp
            tiff_stack_round_path = NULL : varchar(2000)
            tiff_stack_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["tiff_stack_round_begin_ts"] = datetime.utcnow()

                acq_path = (Pipeline.Acquisition & key).fetch1("acquisition_path")
                round_prefix = (Pipeline.AcquisitionRoundPrefix & key).fetch1(
                    "acquisition_round_prefix"
                )
                full_prefix = io.join(acq_path, round_prefix)

                num_channels, shape, fov_len = (
                    Pipeline.AcquisitionRoundMetadata & key
                ).fetch1(
                    "acquisition_round_num_channels",
                    "acquisition_round_shape",
                    "acquisition_round_fov_len",
                )

                path = self.proc_path("tiff_stack_round_path", key)
                tasks = raw_data.ims_to_tiff_stack(
                    full_prefix, num_channels, shape, fov_len, path
                )
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RawDataQaRound(dj.Computed):
            definition = """
            -> TiffStackRound
            ---
            raw_data_qa_round_begin_ts: timestamp
            raw_data_qa_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Fov(dj.Part):
                definition = """
                -> master
                raw_data_qa_round_channel: varchar(10)
                raw_data_qa_round_num: varchar(30)
                ---
                raw_data_qa_round_image: longblob
                """

            def make(self, key):
                primary_key = key.copy()
                key["raw_data_qa_round_begin_ts"] = datetime.utcnow()
                path = (Pipeline.TiffStackRound & key).fetch1("tiff_stack_round_path")

                from starmap import raw_data_qa

                data = raw_data_qa.downsampled(path, prefix="raw_data_qa_round")
                fov_data = [{**primary_key, **dct} for dct in data]
                self.insert1(key)
                self.Fov.insert(fov_data)

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(30)
            ---
            -> [nullable] ColorCorrectionVersion

            preprocess_pixel_rescale_xy = NULL : float
            preprocess_pixel_step_z = NULL : int

            preprocess_psf_dirname = NULL: varchar(2000)
            preprocess_depth_psf_multiplier = NULL: float
            preprocess_deconv_iters = NULL: int

            preprocess_bg_subtract = NULL: float

            preprocess_skip_deconv_encodings = NULL: blob
            """

        @schema
        class Preprocess(dj.Computed):
            definition = """
            -> TiffStack
            -> PreprocessParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class PreprocessRound(dj.Computed, PathTableMixin):
            definition = """
            -> Preprocess
            -> TiffStackRound
            ---
            preprocess_round_begin_ts: timestamp
            preprocess_round_path: varchar(2000)

            preprocess_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["preprocess_round_begin_ts"] = datetime.utcnow()

                from starmap import reconstruction

                path = self.proc_path("preprocess_round_path", key)

                tiff_path = (Pipeline.TiffStackRound & key).fetch1(
                    "tiff_stack_round_path"
                )
                params = (Pipeline.PreprocessParams & key).fetch1()

                corr_version = params["color_correction_version"]
                pixel_rescale_xy = params["preprocess_pixel_rescale_xy"]
                pixel_step_z = params["preprocess_pixel_step_z"]
                psf_path = params["preprocess_psf_dirname"]
                depth_psf_multiplier = params["preprocess_depth_psf_multiplier"]
                deconv_iters = params["preprocess_deconv_iters"]
                bg_subtract = params["preprocess_bg_subtract"]
                skip_encodings = params["preprocess_skip_deconv_encodings"]

                query = (
                    Pipeline.Acquisition.AcquisitionChannel()
                    * Pipeline.ColorCorrection()
                )
                query = query & key & {"color_correction_version": corr_version}
                zoom_xy = query.fetch("acquisition_channel", "zoom_xy")
                zoom_xy = dict(zip(*zoom_xy))

                # TODO: Find a better way to get this?
                deconv_channels = []
                query = Pipeline.Acquisition.AcquisitionChannel & key
                acq_channels = query.fetch(order_by="acquisition_channel")
                for acq_channel in acq_channels:
                    encoding = acq_channel["acquisition_channel_encoding"]
                    if encoding in {"", "null", None}:
                        continue
                    if skip_encodings is not None and encoding in skip_encodings:
                        continue
                    deconv_channels.append(acq_channel["acquisition_channel"])

                tasks = reconstruction.preprocess_tiff_stack(
                    tiff_path,
                    deconv_channels,
                    path,
                    zoom_xy,
                    pixel_rescale_xy,
                    pixel_step_z,
                    psf_path,
                    depth_psf_multiplier,
                    deconv_iters,
                    bg_subtract,
                )
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(30)
            ---
            algorithm: varchar(200)
            layout = NULL: blob
            stitch_channel = NULL: blob
            chunks: blob
            num_threads = NULL: int
            trim = NULL: blob
            use_gpu = NULL: tinyint
            """

        @schema
        class StitchRound(dj.Computed, PathTableMixin):
            definition = """
            -> PreprocessRound
            -> StitchParams
            ---
            stitch_round_begin_ts: timestamp
            stitch_round_path: varchar(2000)
            stitch_round_solutions_path: varchar(2000)

            stitch_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["stitch_round_begin_ts"] = datetime.utcnow()
                rnd = key["acquisition_round"]
                tiff_path = (Pipeline.PreprocessRound & key).fetch1(
                    "preprocess_round_path"
                )

                query = Pipeline.AcquisitionRoundMetadata & key
                (
                    stitch_params,
                    resolution,
                    shape,
                    num_channels,
                    dtype,
                    fov_len,
                ) = query.fetch1(
                    "acquisition_round_stitch_params",
                    "acquisition_round_resolution",
                    "acquisition_round_shape",
                    "acquisition_round_num_channels",
                    "acquisition_round_dtype",
                    "acquisition_round_fov_len",
                )

                ts_params = (Pipeline.PreprocessParams & key).fetch1()
                rescale_xy = ts_params["preprocess_pixel_rescale_xy"]
                if rescale_xy is not None:
                    resolution = tuple(
                        resolution[0],
                        int(resolution[1] * rescale_xy),
                        int(resolution[2] * rescale_xy),
                    )
                    stitch_params = tuple(
                        stitch_params[0],
                        int(stitch_params[1] / rescale_xy),
                        int(stitch_params[2] / rescale_xy),
                    )

                channel_coords = (
                    Pipeline.Acquisition.AcquisitionChannel().encoding_coords(key)
                )

                path = self.proc_path("stitch_round_path", key)
                solutions_path = self.proc_path("stitch_round_solutions_path", key)

                params = (Pipeline.StitchParams & key).fetch1()

                algorithm = params["algorithm"]
                layout = params["layout"]
                stitch_channel = params["stitch_channel"]
                chunks = params["chunks"]
                num_threads = params["num_threads"]
                trim = params["trim"]
                use_gpu = params["use_gpu"]

                if layout is None:
                    acq_path = (Pipeline.Acquisition & key).fetch1("acquisition_path")
                    round_prefix = (Pipeline.AcquisitionRoundPrefix & key).fetch1(
                        "acquisition_round_prefix"
                    )
                    full_prefix = io.join(acq_path, round_prefix)
                    layout = raw_data.extract_layout(full_prefix)

                from starmap import stitch

                tasks = stitch.stitch_round(
                    tiff_path,
                    resolution,
                    shape,
                    num_channels,
                    dtype,
                    fov_len,
                    rnd,
                    channel_coords,
                    path,
                    solutions_path=solutions_path,
                    stitch_params=stitch_params,
                    overwrite=True,
                    algorithm=algorithm,
                    layout=layout,
                    stitch_channel=stitch_channel,
                    chunks=chunks,
                    num_threads=num_threads,
                    trim=trim,
                    use_gpu=use_gpu,
                )
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchRoundConvert(dj.Computed, PathTableMixin):
            definition = """
            -> StitchRound
            ---
            stitch_round_convert_begin_ts: timestamp

            stitch_round_convert_z_path: varchar(2000)
            stitch_round_convert_viz_path: varchar(2000)
            stitch_round_convert_viz_z_path: varchar(2000)
            stitch_round_convert_tiff_path: varchar(2000)

            stitch_round_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_round_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "stitch_round_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="image"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchRoundViz(dj.Computed, PathTableMixin):
            definition = """
            -> StitchRoundConvert
            ---
            stitch_round_viz_begin_ts: timestamp

            stitch_round_viz_payload: longblob
            stitch_round_viz_z_payload: longblob

            stitch_round_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_round_viz_begin_ts"] = datetime.utcnow()
                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.StitchRoundConvert, "stitch_round_convert_viz"
                )
                key["stitch_round_viz_payload"] = viz.round_viz(key, kind="3d")
                key["stitch_round_viz_z_payload"] = viz.round_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class StitchConvertDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> PreprocessParams
            -> StitchParams
            ---
            stitch_convert_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                stitch_rnds = (Pipeline.StitchRoundConvert & key).fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                num_stitch = len(stitch_rnds)
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                if num_stitch != num_acq:
                    logger.info(
                        "Stitch convert still in process for %s - acquired: %d, stitched: %d",
                        key,
                        num_acq,
                        num_stitch,
                    )
                    return

                self.insert1(key)

        @schema
        class StitchViz(dj.Computed):
            definition = """
            -> StitchConvertDone
            ---
            stitch_viz_payload: longblob
            stitch_viz_z_payload: longblob
            stitch_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.StitchRoundConvert, "stitch_round_convert_viz"
                )
                key["stitch_viz_payload"] = viz.full_viz(key, kind="3d")
                key["stitch_viz_z_payload"] = viz.full_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class RegisterStainParams(dj.Manual):
            definition = """
            register_stain_params_name: varchar(30)
            ---
            register_stain_round_base: int
            register_stain_base: varchar(200)
            register_stain_upsample_factor: int
            """

        @schema
        class RegisterStainRound(dj.Computed, PathTableMixin):
            definition = """
            -> StitchRound
            -> RegisterStainParams
            ---
            register_stain_round_begin_ts: timestamp
            register_stain_round: longblob
            register_stain_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["register_stain_round_begin_ts"] = datetime.utcnow()

                params = (Pipeline.RegisterStainParams & key).fetch1()
                round_base = params["register_stain_round_base"]
                stain_base = params["register_stain_base"]
                upsample_factor = params["register_stain_upsample_factor"]

                rnd_base_key = {**key, "acquisition_round": round_base}
                # TODO: Can this check be moved up into the key_source.
                if len(Pipeline.StitchRound & rnd_base_key) == 0:
                    rnd = key["acquisition_round"]
                    logger.info(
                        "Cannot register round %d until base rnd %d is done",
                        rnd,
                        round_base,
                    )
                    return

                def sel(d):
                    d = pipeline_utils.sel_coord(d, "encoding", stain_base)
                    return d.squeeze(["round", "channel"])

                stitch_path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                data_stitch_full = storage.read_array(stitch_path)
                data_stitch = sel(data_stitch_full)

                stitch_base_path = (Pipeline.StitchRound & rnd_base_key).fetch1(
                    "stitch_round_path"
                )
                data_base_full = storage.read_array(stitch_base_path)
                data_base = sel(data_base_full)

                data_base, data_stitch = xr.align(data_base, data_stitch, copy=False)

                from starmap import registration

                # TODO: Add attributes here
                shifts = registration.calculate_shifts(
                    data_base, data_stitch, upsample_factor
                )

                (shifts,) = dask.compute(shifts)

                # Same shift for all channels.
                num_channels = len(data_stitch_full["channel"])
                shifts = xr.concat([shifts for _ in range(num_channels)], dim="channel")
                shifts["channel"] = data_stitch_full["channel"]

                key["register_stain_round"] = shifts.to_dict()

                self.insert1(key)

        @schema
        class RegisterStainDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> PreprocessParams
            -> StitchParams
            -> RegisterStainParams
            ---
            register_stain_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                reg_rnds = (Pipeline.RegisterStainRound & key).fetch(
                    "acquisition_round"
                )
                num_reg = len(reg_rnds)
                if num_acq != num_reg:
                    logger.info(
                        "Stain registration still in process for %s - acquired: %d, stitched: %d",
                        key,
                        num_acq,
                        num_reg,
                    )
                    return
                self.insert1(key)

        @schema
        class RegisterCombParams(dj.Manual):
            definition = """
            register_comb_params_name: varchar(30)
            ---
            register_comb_channel_base = NULL : int
            register_comb_upsample_factor = NULL : int
            """

        @schema
        class RegisterComb(dj.Computed, PathTableMixin):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> PreprocessParams
            -> StitchParams
            -> RegisterCombParams
            ---
            register_comb_begin_ts: timestamp
            register_comb = NULL : longblob
            register_comb_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["register_comb_begin_ts"] = datetime.utcnow()

                query = Pipeline.Acquisition.AcquisitionRound
                comb = {"acquisition_round_kind": "combinatorial"}
                num_comb_rounds = len(query & key & comb)

                if num_comb_rounds > 1:
                    query = Pipeline.Acquisition.AcquisitionRound * Pipeline.StitchRound
                    comb = {"acquisition_round_kind": "combinatorial"}
                    paths = (query & key & comb).fetch(
                        "stitch_round_path", order_by="acquisition_round"
                    )
                    if len(paths) != num_comb_rounds:
                        logger.info(
                            "Cannot do combinatorial registration until combinatorial rounds are stitched"
                        )
                        return

                    params = (Pipeline.RegisterCombParams & key).fetch1()
                    channel_base = params["register_comb_channel_base"]
                    upsample_factor = params["register_comb_upsample_factor"]

                    data = storage.read_rounds(paths)
                    data = pipeline_utils.sel_coord(data, "encoding", "combinatorial")

                    from starmap import registration

                    shifts = registration.calculate_dot_shifts(
                        data, chn_base=channel_base, upsample_factor=upsample_factor
                    )
                    (shifts,) = dask.compute(shifts)
                    key["register_comb"] = shifts.to_dict()

                self.insert1(key)

        @schema
        class RegisterFullParams(dj.Manual):
            definition = """
            register_full_params_name: varchar(30)
            ---
            register_full_depth: blob
            register_full_interpolation_order: int
            register_full_params_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterFullRound(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterStainRound
            -> RegisterComb
            -> RegisterFullParams
            ---
            register_full_round_begin_ts: timestamp

            register_full_round_shifts: longblob
            register_full_round_path: varchar(2000)

            register_full_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # TODO: only restrict to RegisterComb if round kind is combinatorial.
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["register_full_round_begin_ts"] = datetime.utcnow()

                params = (Pipeline.RegisterFullParams & key).fetch1()
                depth = params["register_full_depth"]
                order = params["register_full_interpolation_order"]

                from starmap import registration

                kind = (Pipeline.Acquisition.AcquisitionRound & key).fetch1(
                    "acquisition_round_kind"
                )

                # Get the stain-based shift for the stain channels
                shifts = (Pipeline.RegisterStainRound & key).fetch1(
                    "register_stain_round"
                )
                shifts = xr.DataArray.from_dict(shifts)
                shifts = shifts.sel(shift=range(3))

                shifts_comb = (Pipeline.RegisterComb & key).fetch1("register_comb")
                if kind == "combinatorial" and shifts_comb is not None:
                    shifts_comb = xr.DataArray.from_dict(shifts_comb)
                    # Select current round and shift_kind=2 (full shift)
                    shifts_comb = shifts_comb.sel(
                        round=key["acquisition_round"], shift_kind=2, shift=range(3)
                    )

                    # Get the stain-base shift for the first combinatorial round.
                    key_comb_base = key.copy()
                    del key_comb_base["acquisition_round"]
                    query_comb_base = (
                        Pipeline.RegisterStainRound
                        * Pipeline.Acquisition.AcquisitionRound
                    )
                    query_comb_base = (
                        query_comb_base
                        & key_comb_base
                        & {"acquisition_round_kind": "combinatorial"}
                    )

                    shifts_comb_base_all = query_comb_base.fetch(
                        "register_stain_round", order_by="acquisition_round"
                    )
                    shifts_comb_base = xr.DataArray.from_dict(shifts_comb_base_all[0])
                    shifts_comb_base = shifts_comb_base.sel(shift=range(3))

                    shifts = registration.combine_shifts(
                        shifts, shifts_comb, shifts_comb_base
                    )

                    # fsspec with gcsfs does not like scalar xarray coords: keep rounds as a dim, drop kind.
                    shifts = shifts.drop_vars("shift_kind")

                key["register_full_round_shifts"] = shifts.to_dict()

                stitch_path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                data_stitch = storage.read_array(stitch_path)
                data_stitch = data_stitch.squeeze("round")

                # z,y,x shifts (ignore error and diffphase values)
                shifts = shifts.sel(shift=[0, 1, 2])
                data_stitch, shifts = registration.align(data_stitch, shifts)
                data_reg = registration.apply_shifts(data_stitch, shifts, depth, order)
                data_reg = data_reg.expand_dims("round")

                path = self.proc_path("register_full_round_path", key)
                tasks = storage.write_array(data_reg, path, overwrite=True)
                dask.compute(tasks)

                self.insert1(key)

        @schema
        class RegisterDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> PreprocessParams
            -> StitchParams
            -> RegisterStainParams
            -> RegisterCombParams
            -> RegisterFullParams
            ---
            register_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                reg_rnds = (Pipeline.RegisterFullRound & key).fetch("acquisition_round")
                num_reg = len(reg_rnds)
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                if num_reg != num_acq:
                    logger.info(
                        "Registration still in progress -- acquired: %d, registered: %d, key=%s",
                        num_acq,
                        num_reg,
                        key,
                    )
                    return
                self.insert1(key)

        @schema
        class RegisterFullRoundConvert(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterFullRound
            ---
            register_full_round_convert_begin_ts: timestamp

            register_full_round_convert_z_path: varchar(2000)
            register_full_round_convert_viz_path: varchar(2000)
            register_full_round_convert_viz_z_path: varchar(2000)
            register_full_round_convert_tiff_path: varchar(2000)

            register_full_round_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["register_full_round_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.RegisterFullRound & key).fetch1(
                    "register_full_round_path"
                )
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "register_full_round_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="image"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterFullRoundViz(dj.Computed):
            definition = """
            -> RegisterFullRoundConvert
            ---
            register_full_round_viz_payload: longblob
            register_full_round_viz_z_payload: longblob
            """

            def make(self, key):
                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterFullRoundConvert,
                    "register_full_round_convert_viz",
                )
                key["register_full_round_viz_payload"] = viz.round_viz(key, kind="3d")
                key["register_full_round_viz_z_payload"] = viz.round_viz(
                    key, kind="zmax"
                )
                self.insert1(key)

        @schema
        class RegisterViz(dj.Computed):
            definition = """
            -> RegisterDone
            ---
            register_viz_payload: longblob
            register_viz_z_payload: longblob
            register_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                # Need to wait for all conversions to be done before doing visualizations.
                reg_rnds = (Pipeline.RegisterFullRoundConvert & key).fetch(
                    "acquisition_round"
                )
                num_reg = len(reg_rnds)
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                if num_reg != num_acq:
                    logger.info(
                        "Registration conversions still in progress -- acquired: %d, registered: %d, key=%s",
                        num_acq,
                        num_reg,
                        key,
                    )
                    return

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterFullRoundConvert,
                    "register_full_round_convert_viz",
                )
                key["register_viz_payload"] = viz.full_viz(key, kind="3d")
                key["register_viz_z_payload"] = viz.full_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class FeaturizeSparseParams(dj.Manual):
            definition = """
            featurize_sparse_params_name: varchar(30)
            ---
            featurize_sparse_minmass = NULL : int
            featurize_sparse_diameter_nm: int
            featurize_sparse_separation_nm: int
            featurize_sparse_crop_nm: int
            """

        @schema
        class FeaturizeSparse(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterDone
            -> FeaturizeSparseParams
            ---
            featurize_sparse_begin_ts: timestamp
            featurize_sparse_coords_path: varchar(2000)
            featurize_sparse_signal_path: varchar(2000)
            featurize_sparse_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["featurize_sparse_begin_ts"] = datetime.utcnow()

                coords_path = self.proc_path("featurize_sparse_coords_path", key)
                signal_path = self.proc_path("featurize_sparse_signal_path", key)

                params = (Pipeline.FeaturizeSparseParams & key).fetch1()
                minmass = params["featurize_sparse_minmass"]
                diameter_nm = params["featurize_sparse_diameter_nm"]
                separation_nm = params["featurize_sparse_separation_nm"]
                crop_nm = params["featurize_sparse_crop_nm"]

                paths_reg = (Pipeline.RegisterFullRound & key).fetch(
                    "register_full_round_path", order_by="acquisition_round"
                )
                data_reg = storage.read_rounds(paths_reg)

                from starmap import featurization

                # Turn off overlap.  It is too expensive for dask, and only
                # results in losing a few sparse dots at the chunk boundaries.
                ddf_coords, ddf_signal = featurization.featurize_xr(
                    data_reg,
                    diameter_nm,
                    minmass,
                    separation_nm,
                    crop_nm,
                    overlap=False,
                )
                ddf_coords.attrs.setdefault("processing", []).append(params)
                ddf_signal.attrs.setdefault("processing", []).append(params)

                tasks = [
                    storage.write_df(ddf_coords, coords_path),
                    storage.write_df(ddf_signal, signal_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NormalizeParams(dj.Manual):
            definition = """
            normalize_params_name: varchar(30)
            ---
            normalize_channel_base = NULL: int
            """

        @schema
        class NormalizeRound(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterFullRound
            -> NormalizeParams
            ---
            normalize_round_begin_ts: timestamp
            normalize_round_path: varchar(2000)
            normalize_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # Join to AcquisitionRound to get acquisition_round_kind value.
                is_comb = {"acquisition_round_kind": "combinatorial"}
                return (
                    (super().key_source * Pipeline.Acquisition.AcquisitionRound)
                    & (Pipeline.Processing * Pipeline.Specification)
                    & is_comb
                )

            def make(self, key):
                key["normalize_round_begin_ts"] = datetime.utcnow()
                params = (Pipeline.NormalizeParams & key).fetch1()
                channel_base = params["normalize_channel_base"]

                reg_round = (Pipeline.RegisterFullRound & key).fetch1()

                if not channel_base:  # No normalization, just re-use registration data.
                    key["normalize_round_path"] = reg_round["register_full_round_path"]
                else:
                    path_reg = reg_round["register_full_round_path"]
                    data_reg = storage.read_array(path_reg)
                    data_reg = pipeline_utils.sel_coord(
                        data_reg, "encoding", "combinatorial"
                    )
                    from starmap import featurization

                    data_norm = featurization.normalize_arr(data_reg, channel_base)
                    path = self.proc_path("normalize_round_path", key)
                    tasks = storage.write_array(data_norm, path, overwrite=True)
                    dask.compute(tasks)

                self.insert1(key)

        @schema
        class NormalizeDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> PreprocessParams
            -> StitchParams
            -> RegisterStainParams
            -> RegisterCombParams
            -> RegisterFullParams
            -> NormalizeParams
            ---
            normalize_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                is_comb = {"acquisition_round_kind": "combinatorial"}
                num_comb = len(Pipeline.Acquisition.AcquisitionRound & key & is_comb)
                norm_rnds = (Pipeline.NormalizeRound & key).fetch("acquisition_round")
                num_norm = len(norm_rnds)
                if num_comb != num_norm:
                    logger.info(
                        "Normalization still in progress -- acquired: %d, normalized: %d, key=%s",
                        num_comb,
                        num_norm,
                        key,
                    )
                    return
                self.insert1(key)

        @schema
        class NormalizeRoundConvert(dj.Computed, PathTableMixin):
            definition = """
            -> NormalizeRound
            ---
            normalize_round_convert_begin_ts: timestamp

            normalize_round_convert_z_path: varchar(2000)
            normalize_round_convert_viz_path: varchar(2000)
            normalize_round_convert_viz_z_path: varchar(2000)
            normalize_round_convert_tiff_path: varchar(2000)

            normalize_round_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["normalize_round_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.NormalizeRound & key).fetch1("normalize_round_path")
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "normalize_round_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="image"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NormalizeViz(dj.Computed):
            definition = """
            -> NormalizeDone
            ---
            normalize_viz_payload: longblob
            normalize_viz_z_payload: longblob
            normalize_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                # Need to wait for all conversions to be done before doing visualizations.
                norm_rnds = (Pipeline.NormalizeRoundConvert & key).fetch(
                    "acquisition_round"
                )
                num_norm = len(norm_rnds)
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                if num_norm != num_acq:
                    logger.info(
                        "Normalization conversions still in progress -- acquired: %d, normalized: %d, key=%s",
                        num_acq,
                        num_norm,
                        key,
                    )
                    return

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.NormalizeRoundConvert, "normalize_round_convert_viz"
                )
                key["normalize_viz_payload"] = viz.full_viz(key, kind="3d")
                key["normalize_viz_z_payload"] = viz.full_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class FeaturizeParams(dj.Manual):
            definition = """
            featurize_params_name: varchar(30)
            ---
            featurize_minmass = NULL : int
            featurize_diameter_nm: int
            featurize_separation_nm: int
            featurize_crop_nm: int
            featurize_confidence_threshold: float
            """

        @schema
        class Featurize(dj.Computed, PathTableMixin):
            definition = """
            -> NormalizeDone
            -> FeaturizeParams
            ---
            featurize_begin_ts: timestamp
            featurize_coords_path: varchar(2000)
            featurize_signal_path: varchar(2000)
            featurize_gene_path: varchar(2000)
            featurize_barcode_path: varchar(2000)
            featurize_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["featurize_begin_ts"] = datetime.utcnow()

                featurize_coords_path = self.proc_path("featurize_coords_path", key)
                featurize_signal_path = self.proc_path("featurize_signal_path", key)
                featurize_gene_path = self.proc_path("featurize_gene_path", key)
                featurize_barcode_path = self.proc_path("featurize_barcode_path", key)

                barcode_map = (Pipeline.Acquisition & key).fetch1(
                    "acquisition_barcode_map"
                )

                params = (Pipeline.FeaturizeParams & key).fetch1()
                minmass = params["featurize_minmass"]
                diameter_nm = params["featurize_diameter_nm"]
                separation_nm = params["featurize_separation_nm"]
                crop_nm = params["featurize_crop_nm"]
                confidence_threshold = params["featurize_confidence_threshold"]

                paths_norm = (Pipeline.NormalizeRound & key).fetch(
                    "normalize_round_path", order_by="acquisition_round"
                )
                data_norm = storage.read_rounds(paths_norm)

                from starmap import featurization

                # Returns: ddf_coords, ddf_signal, ddf_gene, ddf_barcode
                result = featurization.featurize_combinatorial_xr(
                    data_norm,
                    diameter_nm,
                    minmass,
                    separation_nm,
                    crop_nm,
                    barcode_map,
                    confidence_threshold,
                )

                tasks = []
                paths = [
                    featurize_coords_path,
                    featurize_signal_path,
                    featurize_gene_path,
                    featurize_barcode_path,
                ]
                for ddf, path in zip(result, paths):
                    ddf.attrs.setdefault("processing", []).append(params)
                    task = storage.write_df(ddf, path)
                    tasks.append(task)

                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(30)
            ---
            nucleus_round_base: int
            nucleus_stain_base: varchar(200)
            model_type = 'cyto' : enum("cyto", "nuclei")
            diameter_um: float
            gpu = 1 : tinyint
            net_avg = 1 : tinyint
            tile = 1 : tinyint
            cellprob_threshold = 0 : float
            augment = 0 : tinyint
            filter_sigma_nm = NULL : int
            """

        @schema
        class NucleusSegment(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterDone
            -> NucleusSegmentParams
            ---
            nucleus_segment_begin_ts: timestamp
            nucleus_segment_path: varchar(2000)
            nucleus_segment_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # TODO: Restrict by projection of round_base to only depend on single round.
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["nucleus_segment_begin_ts"] = datetime.utcnow()

                params = (Pipeline.NucleusSegmentParams & key).fetch1()
                round_base = params["nucleus_round_base"]
                stain_base = params["nucleus_stain_base"]
                model_type = params["model_type"]
                diameter_um = params["diameter_um"]
                gpu = params["gpu"]
                net_avg = params["net_avg"]
                tile = params["tile"]
                cellprob_threshold = params["cellprob_threshold"]
                augment = params["augment"]
                filter_sigma_nm = params["filter_sigma_nm"]

                query = (
                    Pipeline.RegisterFullRound & key & {"acquisition_round": round_base}
                )
                path_reg = query.fetch1("register_full_round_path")
                data_reg = storage.read_array(path_reg)
                data_reg = pipeline_utils.sel_coord(data_reg, "encoding", stain_base)

                from starmap import segmentation

                data = segmentation.segment_nucleus_arr(
                    data_reg,
                    model_type,
                    diameter_um,
                    gpu,
                    net_avg,
                    tile,
                    cellprob_threshold,
                    augment,
                    filter_sigma_nm,
                )
                data.attrs.setdefault("processing", []).append(params)

                path = self.proc_path("nucleus_segment_path", key)
                tasks = storage.write_array(data, path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusSegmentConvert(dj.Computed, PathTableMixin):
            definition = """
            -> NucleusSegment
            ---
            nucleus_segment_convert_begin_ts: timestamp

            nucleus_segment_convert_z_path: varchar(2000)
            nucleus_segment_convert_viz_path: varchar(2000)
            nucleus_segment_convert_viz_z_path: varchar(2000)
            nucleus_segment_convert_tiff_path: varchar(2000)

            nucleus_segment_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["nucleus_segment_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.NucleusSegment & key).fetch1("nucleus_segment_path")
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "nucleus_segment_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="segmentation"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellSegmentParams(dj.Manual):
            definition = """
            cell_segment_params_name: varchar(30)
            ---
            cell_round_base: int
            cell_stain_base: varchar(200)
            nucleus_round_base: int
            nucleus_stain_base: varchar(200)
            diameter_um: float
            gpu = 1 : tinyint
            net_avg = 1 : tinyint
            tile = 1 : tinyint
            cellprob_threshold = 0 : float
            augment = 0 : tinyint
            filter_sigma_nm = NULL : int
            """

        @schema
        class CellSegment(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterDone
            -> CellSegmentParams
            ---
            cell_segment_begin_ts: timestamp
            cell_segment_path: varchar(2000)
            cell_segment_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # TODO: Restrict by projection of round_base to only depend on single round.
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["cell_segment_begin_ts"] = datetime.utcnow()

                params = (Pipeline.CellSegmentParams & key).fetch1()

                cell_round_base = params["cell_round_base"]
                cell_stain_base = params["cell_stain_base"]
                nucleus_round_base = params["nucleus_round_base"]
                nucleus_stain_base = params["nucleus_stain_base"]

                diameter_um = params["diameter_um"]
                gpu = params["gpu"]
                net_avg = params["net_avg"]
                tile = params["tile"]
                cellprob_threshold = params["cellprob_threshold"]
                augment = params["augment"]
                filter_sigma_nm = params["filter_sigma_nm"]

                cell_query = (
                    Pipeline.RegisterFullRound
                    & key
                    & {"acquisition_round": cell_round_base}
                )
                cell_path = cell_query.fetch1("register_full_round_path")
                cell_data_rnd = storage.read_array(cell_path)
                cell_data = pipeline_utils.sel_coord(
                    cell_data_rnd, "encoding", cell_stain_base
                )

                nucleus_query = (
                    Pipeline.RegisterFullRound
                    & key
                    & {"acquisition_round": nucleus_round_base}
                )
                nucleus_path = nucleus_query.fetch1("register_full_round_path")
                nucleus_data_rnd = storage.read_array(nucleus_path)
                nucleus_data = pipeline_utils.sel_coord(
                    nucleus_data_rnd, "encoding", nucleus_stain_base
                )

                from starmap import segmentation

                data = segmentation.segment_cell_arr(
                    cell_data,
                    nucleus_data,
                    diameter_um,
                    gpu,
                    net_avg,
                    tile,
                    cellprob_threshold,
                    augment,
                    filter_sigma_nm,
                )
                data.attrs.setdefault("processing", []).append(params)

                path = self.proc_path("cell_segment_path", key)
                tasks = storage.write_array(data, path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellSegmentConvert(dj.Computed, PathTableMixin):
            definition = """
            -> CellSegment
            ---
            cell_segment_convert_begin_ts: timestamp

            cell_segment_convert_z_path: varchar(2000)
            cell_segment_convert_viz_path: varchar(2000)
            cell_segment_convert_viz_z_path: varchar(2000)
            cell_segment_convert_tiff_path: varchar(2000)

            cell_segment_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["cell_segment_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.CellSegment & key).fetch1("cell_segment_path")
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "cell_segment_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="segmentation"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellExpandParams(dj.Manual):
            definition = """
            cell_expand_params_name: varchar(30)
            ---
            footprint_nm: int
            iterations: int
            """

        @schema
        class CellExpand(dj.Computed, PathTableMixin):
            definition = """
            -> CellSegment
            -> CellExpandParams
            ---
            cell_expand_begin_ts: timestamp
            cell_expand_path: varchar(2000)
            cell_expand_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["cell_expand_begin_ts"] = datetime.utcnow()

                params = (Pipeline.CellExpandParams & key).fetch1()
                footprint_nm = params["footprint_nm"]
                iterations = params["iterations"]

                segment_path = (Pipeline.CellSegment & key).fetch1("cell_segment_path")
                data_seg = storage.read_array(segment_path)

                from starmap import segmentation

                data = segmentation.segment_dilation_arr(
                    data_seg, footprint_nm, iterations
                )
                data.attrs.setdefault("processing", []).append(params)

                path = self.proc_path("cell_expand_path", key)
                tasks = storage.write_array(data, path)

                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CellExpandConvert(dj.Computed, PathTableMixin):
            definition = """
            -> CellExpand
            ---
            cell_expand_convert_begin_ts: timestamp

            cell_expand_convert_z_path: varchar(2000)
            cell_expand_convert_viz_path: varchar(2000)
            cell_expand_convert_viz_z_path: varchar(2000)
            cell_expand_convert_tiff_path: varchar(2000)

            cell_expand_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["cell_expand_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")
                arr = storage.read_array(path)
                arr_z = utils.max_z(arr)
                prefix = "cell_expand_convert"
                tasks = [
                    self.write_z_proj(arr_z, prefix, key),
                    self.write_viz(arr, arr_z, prefix, key, layer_type="segmentation"),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class SegmentViz(dj.Computed):
            definition = """
            -> NucleusSegmentConvert
            -> CellExpandConvert
            ---
            segment_viz_payload: longblob
            segment_viz_z_payload: longblob
            segment_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["segment_viz_payload"] = pipeline_utils.segment_viz(Pipeline, key)
                key["segment_viz_z_payload"] = pipeline_utils.segment_viz(
                    Pipeline, key, z_max=True
                )
                self.insert1(key)

        @schema
        class ConvexHull(dj.Computed, PathTableMixin):
            definition = """
            -> CellExpand
            ---
            convex_hull_begin_ts: timestamp
            convex_hull_path: varchar(2000)
            convex_hull_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["convex_hull_begin_ts"] = datetime.utcnow()
                from starmap import segmentation

                diameter_um = (Pipeline.CellSegmentParams & key).fetch1("diameter_um")
                footprint_nm, iterations = (Pipeline.CellExpandParams & key).fetch1(
                    "footprint_nm", "iterations"
                )

                cell_expand_path = (Pipeline.CellExpand & key).fetch1(
                    "cell_expand_path"
                )
                cell_expand = storage.read_array(cell_expand_path)

                df_convex_hull = segmentation.find_hulls_arr(
                    cell_expand, diameter_um, footprint_nm, iterations
                )

                # This is small-ish data, so can be can be consolidated into a few partitions.
                # df_convex_hull = df_convex_hull.repartition(npartitions=10)

                convex_hull_path = self.proc_path("convex_hull_path", key)
                tasks = storage.write_df(df_convex_hull, convex_hull_path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class FeatureSegmentJoin(dj.Computed, PathTableMixin):
            definition = """
            -> Featurize
            -> CellExpand
            ---
            feature_segment_join_begin_ts: timestamp
            feature_segment_join_path: varchar(2000)
            feature_segment_join_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["feature_segment_join_begin_ts"] = datetime.utcnow()

                ddf_coords_path = (Pipeline.Featurize & key).fetch1(
                    "featurize_coords_path"
                )
                ddf_coords = storage.read_df(ddf_coords_path)

                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_hull_join = feature_segment_join.join(
                    ddf_coords, segment_arr.squeeze(["round", "channel"])
                )

                feature_segment_join_path = self.proc_path(
                    "feature_segment_join_path", key
                )
                tasks = storage.write_df(df_hull_join, feature_segment_join_path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class FeatureSparseSegmentJoin(dj.Computed, PathTableMixin):
            definition = """
            -> FeaturizeSparse
            -> CellExpand
            ---
            feature_sparse_segment_join_begin_ts: timestamp
            feature_sparse_segment_join_path: varchar(2000)
            feature_sparse_segment_join_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["feature_sparse_segment_join_begin_ts"] = datetime.utcnow()

                ddf_coords_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path"
                )
                ddf_coords = storage.read_df(ddf_coords_path)

                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_join = feature_segment_join.join(
                    ddf_coords, segment_arr.squeeze(["round", "channel"])
                )

                path = self.proc_path("feature_sparse_segment_join_path", key)
                tasks = storage.write_df(df_join, path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class AnalyzeCarryOverParams(dj.Manual):
            definition = """
            analyze_carry_over_params_name: varchar(30)
            ---
            analyze_carry_over_round_start: int
            analyze_carry_over_round_stop: int
            analyze_carry_over_channels: blob
            analyze_carry_over_min_quantile: float
            analyze_carry_over_max_quantile: float
            """

        @schema
        class AnalyzeCarryOver(dj.Computed, PathTableMixin):
            definition = """
            -> FeaturizeSparse
            -> FeatureSparseSegmentJoin
            -> AnalyzeCarryOverParams
            ---
            analyze_carry_over_begin_ts: timestamp

            analyze_carry_over_filtered: longblob
            analyze_carry_over: longblob
            analyze_carry_over_per_channel: longblob

            analyze_carry_over_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["analyze_carry_over_begin_ts"] = datetime.utcnow()

                params = (Pipeline.AnalyzeCarryOverParams & key).fetch1()
                min_quantile = params["analyze_carry_over_min_quantile"]
                max_quantile = params["analyze_carry_over_max_quantile"]

                # TODO: Automatically determine rounds and channels, instead of using
                # parameters.
                round_start = params["analyze_carry_over_round_start"]
                round_stop = params["analyze_carry_over_round_stop"]
                channels = params["analyze_carry_over_channels"]

                df_crd_path, df_sig_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path",
                    "featurize_sparse_signal_path",
                )

                df_segjoin_path = (Pipeline.FeatureSparseSegmentJoin & key).fetch1(
                    "feature_sparse_segment_join_path"
                )

                ddf_crd = storage.read_df(df_crd_path)
                ddf_sig = storage.read_df(df_sig_path)
                ddf_segjoin = storage.read_df(df_segjoin_path)

                ddf_crd = utils.df_filter(
                    ddf_crd, round_start, round_stop, channels, suffix="_detected"
                )
                ddf_sig = utils.df_filter(ddf_sig, round_start, round_stop, channels)

                df_crd, df_sig, df_segjoin = dask.compute(ddf_crd, ddf_sig, ddf_segjoin)

                from starmap import quantification

                df_fi, df_st, df_sc = quantification.calculate_carry_over_correction(
                    df_crd, df_sig, df_segjoin, min_quantile, max_quantile
                )

                key["analyze_carry_over_filtered"] = storage.pd_to_bytes(df_fi)
                key["analyze_carry_over"] = storage.pd_to_bytes(df_st)
                key["analyze_carry_over_per_channel"] = storage.pd_to_bytes(df_sc)

                self.insert1(key)

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(30)
            ---
            analyse_params_bg_subtract = NULL: blob
            """

        @schema
        class Analyze(dj.Computed, PathTableMixin):
            definition = """
            -> NucleusSegment
            -> CellExpand
            -> AnalyzeParams
            ---
            analyze_begin_ts: timestamp

            analyze_com_path: varchar(2000)
            analyze_signal_path: varchar(2000)

            analyze_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["analyze_begin_ts"] = datetime.utcnow()

                nuc_seg_path = (Pipeline.NucleusSegment & key).fetch1(
                    "nucleus_segment_path"
                )
                cell_seg_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                com_path = self.proc_path("analyze_com_path", key)
                signal_path = self.proc_path("analyze_signal_path", key)

                params = (Pipeline.AnalyzeParams & key).fetch1()
                bg_subtraction = params["analyse_params_bg_subtract"]

                register_paths = (Pipeline.RegisterFullRound & key).fetch(
                    "register_full_round_path", order_by="acquisition_round"
                )
                data_reg = storage.read_rounds(register_paths)

                sqdims = ["round", "channel"]
                data_nuc_seg = storage.read_array(nuc_seg_path).squeeze(dim=sqdims)
                data_cell_seg = storage.read_array(cell_seg_path).squeeze(dim=sqdims)

                # TODO: Understand data, make analysis more robust, and remove this.
                if bg_subtraction:
                    # Broadcast in channel dimension.
                    bg_subtraction = np.array(bg_subtraction)[None, :, None, None, None]
                    # Type is uint, so use where to be careful about negative values.
                    data_reg = xr.where(
                        data_reg > bg_subtraction, data_reg - bg_subtraction, 0
                    )

                from starmap import quantification

                df_com, df_signal = quantification.quantify_segments(
                    data_reg, data_nuc_seg, data_cell_seg
                )
                df_com.attrs.setdefault("processing", []).append(params)
                df_signal.attrs.setdefault("processing", []).append(params)

                tasks = [
                    storage.write_df(df_com, com_path),
                    storage.write_df(df_signal, signal_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CorrectCarryOverParams(dj.Manual):
            definition = """
            correct_carry_over_params_name: varchar(30)
            ---
            correct_carry_over_max_delta: int
            correct_carry_over_min_frac: float
            """

        @schema
        class CorrectCarryOver(dj.Computed, PathTableMixin):
            definition = """
            -> Analyze
            -> AnalyzeCarryOver
            -> CorrectCarryOverParams
            ---
            correct_carry_over_begin_ts: timestamp

            correct_carry_over_signal: longblob
            correct_carry_over_matrix: longblob

            correct_carry_over_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["correct_carry_over_begin_ts"] = datetime.utcnow()

                params = (Pipeline.CorrectCarryOverParams & key).fetch1()
                max_delta = params["correct_carry_over_max_delta"]
                min_frac = params["correct_carry_over_min_frac"]

                ana_params = (Pipeline.AnalyzeCarryOverParams & key).fetch1()
                round_start = ana_params["analyze_carry_over_round_start"]
                round_stop = ana_params["analyze_carry_over_round_stop"]
                channels = ana_params["analyze_carry_over_channels"]

                signal_path = (Pipeline.Analyze & key).fetch1("analyze_signal_path")
                ddf_signal = storage.read_df(signal_path).reset_index()

                ddf_signal = utils.df_filter(
                    ddf_signal, round_start, round_stop, channels
                )
                df_signal = ddf_signal.compute()

                carry_over_bytes = (Pipeline.AnalyzeCarryOver & key).fetch1(
                    "analyze_carry_over"
                )
                df_carry_over = storage.bytes_to_pd(carry_over_bytes)

                carry_over_chan_bytes = (Pipeline.AnalyzeCarryOver & key).fetch1(
                    "analyze_carry_over_per_channel"
                )
                df_carry_over_chan = storage.bytes_to_pd(carry_over_chan_bytes)

                from starmap import quantification

                matrix, df_signal_corr = quantification.apply_carry_over_correction(
                    df_signal,
                    df_carry_over,
                    df_carry_over_chan,
                    max_delta=max_delta,
                    min_frac=min_frac,
                )

                # Reduce memory usage by using smaller column types.
                types_dct = {"round": np.int8, "channel": np.int8, "sum": np.float32}
                cols = list(types_dct.keys())
                df_signal_corr = df_signal_corr.reset_index(["round", "channel"])
                df_signal_corr[cols] = df_signal_corr[cols].astype(types_dct)

                key["correct_carry_over_matrix"] = matrix.to_dict()
                key["correct_carry_over_signal"] = storage.pd_to_bytes(df_signal_corr)

                self.insert1(key)

        @schema
        class Specification(dj.Manual):
            definition = """
            specification_params_name: varchar(30)
            ---
            -> [nullable] PreprocessParams
            -> [nullable] StitchParams
            -> [nullable] RegisterStainParams
            -> [nullable] RegisterCombParams
            -> [nullable] RegisterFullParams
            -> [nullable] FeaturizeSparseParams
            -> [nullable] AnalyzeCarryOverParams
            -> [nullable] NormalizeParams
            -> [nullable] FeaturizeParams
            -> [nullable] NucleusSegmentParams
            -> [nullable] CellSegmentParams
            -> [nullable] CellExpandParams
            -> [nullable] AnalyzeParams
            -> [nullable] CorrectCarryOverParams
            """

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            -> Specification
            """

    return schema, Pipeline
