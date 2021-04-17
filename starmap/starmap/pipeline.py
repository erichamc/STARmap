"""Datajoint pipeline schema for starmap pipeline."""
import logging
import os
from datetime import datetime

import dask
import datajoint as dj
import numpy as np
import xarray as xr

from starmap import io, raw_data, selection, storage, utils
from starmap.constants import OUTPUT_DIRS, PROCESSED, VIZ

dj.config["enable_python_native_blobs"] = True
logger = logging.getLogger(__name__)


class PipelineError(Exception):
    pass


def get_models():
    _, models = get_schema_and_models()
    return models


def get_schema_and_models():
    prefix = os.environ["STARMAP_DB_PREFIX"]
    return get_schema_and_models_from_args(prefix, OUTPUT_DIRS)


def get_schema_and_models_from_args(prefix, dirs):
    db_name = f"{prefix}_starmap"
    schema = dj.schema(db_name)

    def read_register(key):
        register_paths = (Pipeline.RegisterShiftRound & key).fetch(
            "register_shift_round_path", order_by="acquisition_round"
        )
        return storage.read_rounds(register_paths)

    def read_stitch(key):
        (z_min, y_min, x_min), stitch_chunks = (Pipeline.StitchDone & key).fetch1(
            "stitch_limits", "stitch_base_chunks"
        )
        path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
        stitch_slices = {"z": slice(z_min), "y": slice(y_min), "x": slice(x_min)}
        return storage.read_array(path, stitch_slices).chunk(stitch_chunks)

    class PathTableMixin:
        """Provides a `path` method for creating a method unique to a db key."""

        _dirs = dirs

        def path(self, column, key, kind):
            """Given a key, provide a unique path based on the base directory, db and table."""
            primary_attrs = set(self.primary_key)
            try:
                primary_key = {a: key[a] for a in primary_attrs}
            except KeyError as err:
                raise PipelineError(
                    "Retreiving with setting full primary key."
                ) from err
            toplevel_dir = self._dirs[kind]
            key_hash = dj.hash.key_hash(primary_key)
            path_full = io.join(
                toplevel_dir, self.database, self.table_name, column, key_hash
            )
            key[column] = path_full
            return path_full

        def write_array_all(self, arr, prefix, key, layer_type):
            arr_z = utils.max_z(arr)

            write_xr = lambda d, p: storage.write_array(d, p, overwrite=True)
            write_cv = lambda d, p: storage.write_cloud_volume(
                d, p, layer_type=layer_type, overwrite=True
            )
            write_tiff = lambda d, p: storage.write_imagej_tiff(
                d, p, compression=("DEFLATE", 5)
            )

            def make_readable_tiff_path(tp):
                dirname = io.dirname(tp)
                basename = io.basename(tp)
                acq = key["acquisition_name"]
                if "acquisition_round" in key:
                    rnd = key["acquisition_round"]
                    basename = f"{acq}-R{rnd}-{basename}.tiff"
                else:
                    basename = f"{acq}-{basename}.tiff"
                return io.join(dirname, basename)

            outputs = [
                ("z_path", PROCESSED, arr_z, write_xr),
                ("viz_path", VIZ, arr, write_cv),
                ("viz_z_path", VIZ, arr_z, write_cv),
                ("tiff_path", VIZ, arr_z, write_tiff),
            ]

            tasks = []
            for (suffix, location, data, func) in outputs:
                column = f"{prefix}_{suffix}"
                path = self.path(column, key, location)
                if suffix == "tiff_path":
                    path = make_readable_tiff_path(path)
                    key[column] = path
                task = func(data, path)
                tasks.append(task)
            return tasks

    class Pipeline:
        @schema
        class DaskCluster(dj.Manual):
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
            run: tinyint
            """

        @schema
        class DaskClusterId(dj.Manual):
            definition = """
            api_token_hash: char(32)
            -> DaskCluster
            ---
            cluster_id: char(64)
            ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class DaskClusterTableJoin(dj.Manual):
            definition = """
            -> DaskCluster
            table_name: varchar(300)
            ---
            stitch_algorithm = NULL : varchar(30)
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
                acquisition_channel_display: varchar(200)
                acquisition_channel_kind: varchar(200)
                """

                def encoding_coords(self, key):
                    fluorophore, encoding, display, kind = (self & key).fetch(
                        "fluorophore",
                        "acquisition_channel_encoding",
                        "acquisition_channel_display",
                        "acquisition_channel_kind",
                        order_by="acquisition_channel",
                    )
                    return {
                        "fluorophore": fluorophore.tolist(),
                        "encoding": encoding.tolist(),
                        "display": display.tolist(),
                        "kind": kind.tolist(),
                    }

            def make(self, key):
                from starmap import pipeline_utils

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
        class AcquisitionRoundMetadata(dj.Computed):
            definition = """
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
                from starmap import pipeline_utils

                pipeline_utils.update_metadata_key(Pipeline, key)
                self.insert1(key)

        @schema
        class RawDataQaRound(dj.Computed):
            definition = """
            -> AcquisitionRoundPrefix
            ---
            raw_data_qa_round_begin_ts: timestamp
            raw_data_qa_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Fov(dj.Part):
                definition = """
                -> master
                ---
                raw_data_qa_round_fov_num: int
                raw_data_qa_round_fov: longblob
                """

            def make(self, key):
                primary_key = key.copy()

                key["raw_data_qa_round_begin_ts"] = datetime.utcnow()
                self.insert1(key)

                rnd = key["acquisition_round"]

                dirname = (Pipeline.Acquisition & key).fetch1("acquisition_path")
                prefix = (Pipeline.AcquisitionRoundPrefix & key).fetch1(
                    "acquisition_round_prefix"
                )
                acq_prefix = io.join(dirname, prefix)

                coords = Pipeline.Acquisition.AcquisitionChannel().encoding_coords(key)

                from starmap import raw_data_qa

                num, arr = raw_data_qa.middle_fov_downsample_maxz(
                    acq_prefix, rnd, coords
                )
                (arr,) = dask.compute(arr)

                fov_data = {
                    **primary_key,
                    "raw_data_qa_round_fov_num": num,
                    "raw_data_qa_round_fov": arr.to_dict(),
                }
                self.Fov.insert1(fov_data)

        @schema
        class TiffStackParams(dj.Manual):
            definition = """
            tiff_stack_params_name: varchar(30)
            ---
            -> [nullable] ColorCorrectionVersion
            tiff_stack_fovs = NULL : blob
            tiff_stack_pixel_rescale_xy = NULL : float
            tiff_stack_pixel_step_z = NULL : int
            """

        @schema
        class TiffStackRound(dj.Computed, PathTableMixin):
            definition = """
            -> AcquisitionRoundMetadata
            -> TiffStackParams
            ---
            tiff_stack_round_begin_ts: timestamp
            tiff_stack_round_path: varchar(2000)

            tiff_stack_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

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

                params = (Pipeline.TiffStackParams & key).fetch1()
                correction_version = params["color_correction_version"]
                fovs = params["tiff_stack_fovs"]
                pixel_rescale_xy = params["tiff_stack_pixel_rescale_xy"]
                pixel_step_z = params["tiff_stack_pixel_step_z"]

                if correction_version is None:
                    color_zoom_xy = None
                else:
                    restrict = {"color_correction_version": correction_version}
                    query = (Pipeline.Acquisition.AcquisitionChannel() & key) * (
                        Pipeline.ColorCorrection() & restrict
                    )
                    color_zoom_xy = query.fetch("acquisition_channel", "zoom_xy")
                    color_zoom_xy = dict(zip(*color_zoom_xy))

                path = self.path("tiff_stack_round_path", key, PROCESSED)
                tasks = raw_data.ims2tiff(
                    full_prefix,
                    num_channels,
                    shape,
                    fov_len,
                    path,
                    color_zoom_xy=color_zoom_xy,
                    fovs=fovs,
                    pixel_rescale_xy=pixel_rescale_xy,
                    pixel_step_z=pixel_step_z,
                )
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(30)
            ---
            preprocess_psf_dirname = NULL: varchar(2000)
            preprocess_depth_psf_multiplier = NULL: float
            preprocess_deconv_iters = NULL: int
            preprocess_bg_subtract = NULL: float
            preprocess_skip_deconv_encodings = NULL: blob
            """

        @schema
        class PreprocessRound(dj.Computed, PathTableMixin):
            definition = """
            -> TiffStackRound
            -> PreprocessParams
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

                path = self.path("preprocess_round_path", key, PROCESSED)

                tiff_path = (Pipeline.TiffStackRound & key).fetch1(
                    "tiff_stack_round_path"
                )
                params = (Pipeline.PreprocessParams & key).fetch1()

                psf_path = params["preprocess_psf_dirname"]
                depth_psf_multiplier = params["preprocess_depth_psf_multiplier"]
                deconv_iters = params["preprocess_deconv_iters"]
                bg_subtract = params["preprocess_bg_subtract"]
                skip_encodings = params["preprocess_skip_deconv_encodings"]

                # TODO: Find a better way to parameterize this.
                channels = []
                query = Pipeline.Acquisition.AcquisitionChannel & key
                acq_channels = query.fetch(order_by="acquisition_channel")
                for acq_channel in acq_channels:
                    encoding = acq_channel["acquisition_channel_encoding"]
                    if encoding in {"", "null", None}:
                        continue
                    if skip_encodings is not None and encoding in skip_encodings:
                        continue
                    channels.append(acq_channel["acquisition_channel"])

                tasks = reconstruction.preprocess_tiff_stack(
                    tiff_path,
                    channels,
                    path,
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
                from starmap import stitch_lib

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

                ts_params = (Pipeline.TiffStackParams & key).fetch1()
                rescale_xy = ts_params["tiff_stack_pixel_rescale_xy"]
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

                path = self.path("stitch_round_path", key, PROCESSED)
                solutions_path = self.path(
                    "stitch_round_solutions_path", key, PROCESSED
                )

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

                tasks = stitch_lib.stitch_round(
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
                data = storage.read_array(path)
                tasks = self.write_array_all(
                    data, "stitch_round_convert", key, layer_type="image"
                )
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
                from starmap import pipeline_utils

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.StitchRoundConvert, "stitch_round_convert_viz"
                )
                key["stitch_round_viz_payload"] = viz.round_viz(key, kind="3d")
                key["stitch_round_viz_z_payload"] = viz.round_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class StitchDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> TiffStackParams
            -> PreprocessParams
            -> StitchParams
            ---
            stitch_limits: blob
            stitch_base_chunks: blob
            stitch_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> StitchDone
                -> StitchRound
                """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                stitch_paths, stitch_rnds = (Pipeline.StitchRound & key).fetch(
                    "stitch_round_path",
                    "acquisition_round",
                    order_by="acquisition_round",
                )
                num_stitch = len(stitch_paths)
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                if num_stitch != num_acq:
                    logger.info(
                        "Stitch still in process for %s - acquired: %d, stitched: %d",
                        key,
                        num_acq,
                        num_stitch,
                    )
                    return

                limits = storage.stitch_limits(stitch_paths)
                z_min, y_min, x_min = limits
                stitch_slices = {
                    "z": slice(z_min),
                    "y": slice(y_min),
                    "x": slice(x_min),
                }
                stitch_base = storage.read_array(stitch_paths[0], stitch_slices)

                primary_key = key.copy()
                key["stitch_limits"] = limits
                key["stitch_base_chunks"] = stitch_base.chunks
                self.insert1(key)

                self.Round.insert(
                    [{**primary_key, "acquisition_round": rnd} for rnd in stitch_rnds]
                )

        @schema
        class StitchConvertDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> TiffStackParams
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
                from starmap import pipeline_utils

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
            -> StitchDone.Round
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
                if len(Pipeline.StitchRound & rnd_base_key) == 0:
                    rnd = key["acquisition_round"]
                    logger.info(
                        "Cannot register round %d until base rnd %d is done",
                        rnd,
                        round_base,
                    )
                    return

                def sel(d):
                    d = selection.sel_coord(d, "encoding", stain_base)
                    return d.squeeze(["round", "channel"])

                data_stitch_full = read_stitch(key)
                data_stitch = sel(data_stitch_full)

                data_base = sel(read_stitch(rnd_base_key))

                from starmap import registration_lib

                # TODO: Add attributes here
                shifts = registration_lib.calculate_shifts(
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
            -> TiffStackParams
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
            definition = """
            -> StitchDone
            -> RegisterCombParams
            ---
            register_comb_begin_ts: timestamp
            register_comb = NULL : longblob
            register_comb_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # TODO: Only needs the rounds of combinatorial kind to be done here.
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["register_comb_begin_ts"] = datetime.utcnow()
                query = Pipeline.Acquisition.AcquisitionRound * Pipeline.StitchRound
                comb = {"acquisition_round_kind": "combinatorial"}
                paths = (query & key & comb).fetch(
                    "stitch_round_path", order_by="acquisition_round"
                )

                if len(paths) > 1:
                    params = (Pipeline.RegisterCombParams & key).fetch1()
                    channel_base = params["register_comb_channel_base"]
                    upsample_factor = params["register_comb_upsample_factor"]

                    limits, chunks = (Pipeline.StitchDone & key).fetch1(
                        "stitch_limits", "stitch_base_chunks"
                    )
                    z_min, y_min, x_min = limits
                    stitch_slices = {
                        "z": slice(z_min),
                        "y": slice(y_min),
                        "x": slice(x_min),
                    }
                    data = storage.read_rounds(paths, stitch_slices, chunks)

                    data = selection.sel_coord(data, "encoding", "combinatorial")

                    from starmap import registration_dots

                    shifts = registration_dots.calculate_shifts(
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
            register_full_smoothing_factor = NULL: float
            register_full_params_end_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterFullRound(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterStainRound
            -> RegisterComb
            -> RegisterFullParams
            ---
            register_full_round_begin_ts: timestamp
            register_full_round: longblob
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
                from starmap import registration_utils

                smoothing_factor = (Pipeline.RegisterFullParams & key).fetch1(
                    "register_full_smoothing_factor"
                )
                # nan is returned for NULL numerics, which we want to be 'None'.
                if np.isnan(smoothing_factor):
                    smoothing_factor = None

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

                    # Calculate full registration.
                    shifts = registration_utils.combine_shifts(
                        shifts, shifts_comb, shifts_comb_base
                    )

                    # fsspec with gcsfs does not like scalar xarray coords: keep rounds as a dim, drop kind.
                    shifts = shifts.drop_vars("shift_kind")

                smoothing_chunks = {
                    "channel": 1,
                    "z_chunk": 1,
                    "y_chunk": -1,
                    "x_chunk": -1,
                    "shift": -1,
                }
                shifts_smoothed = registration_utils.smooth_shifts(
                    shifts, smoothing_chunks, smoothing_factor
                )

                (shifts_smoothed,) = dask.compute(shifts_smoothed)
                key["register_full_round"] = shifts_smoothed.to_dict()

                self.insert1(key)

        @schema
        class RegisterShiftParams(dj.Manual):
            definition = """
            register_shift_params_name: varchar(30)
            ---
            register_shift_depth: blob
            register_shift_interpolation_order: int
            register_shift_params_end_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterShiftRound(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterFullRound
            -> RegisterShiftParams
            ---
            register_shift_round_begin_ts: timestamp

            register_shift_round_path: varchar(2000)

            register_shift_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["register_shift_round_begin_ts"] = datetime.utcnow()
                data_stitch = read_stitch(key)
                data_stitch = data_stitch.squeeze("round")

                params = (Pipeline.RegisterShiftParams & key).fetch1()
                depth = params["register_shift_depth"]
                order = params["register_shift_interpolation_order"]

                shifts = (Pipeline.RegisterFullRound & key).fetch1(
                    "register_full_round"
                )

                # z,y,x shifts (ignore error and diffphase values)
                shifts = xr.DataArray.from_dict(shifts).sel(shift=[0, 1, 2])

                from starmap import registration_lib

                data_reg = registration_lib.apply_shifts(
                    data_stitch, shifts, depth, order
                )
                data_reg = data_reg.expand_dims("round")

                path = self.path("register_shift_round_path", key, PROCESSED)
                tasks = storage.write_array(data_reg, path, overwrite=True)
                dask.compute(tasks)

                self.insert1(key)

        @schema
        class RegisterDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> TiffStackParams
            -> PreprocessParams
            -> StitchParams
            -> RegisterStainParams
            -> RegisterCombParams
            -> RegisterFullParams
            -> RegisterShiftParams
            ---
            register_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                reg_rnds = (Pipeline.RegisterShiftRound & key).fetch(
                    "acquisition_round"
                )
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
        class RegisterShiftRoundConvert(dj.Computed, PathTableMixin):
            definition = """
            -> RegisterShiftRound
            ---
            register_shift_round_convert_begin_ts: timestamp

            register_shift_round_convert_z_path: varchar(2000)
            register_shift_round_convert_viz_path: varchar(2000)
            register_shift_round_convert_viz_z_path: varchar(2000)
            register_shift_round_convert_tiff_path: varchar(2000)

            register_shift_round_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["register_shift_round_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.RegisterShiftRound & key).fetch1(
                    "register_shift_round_path"
                )
                data = storage.read_array(path)
                tasks = self.write_array_all(
                    data, "register_shift_round_convert", key, layer_type="image"
                )
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterShiftRoundViz(dj.Computed):
            definition = """
            -> RegisterShiftRoundConvert
            ---
            register_shift_round_viz_payload: longblob
            register_shift_round_viz_z_payload: longblob
            """

            def make(self, key):
                from starmap import pipeline_utils

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterShiftRoundConvert,
                    "register_shift_round_convert_viz",
                )
                key["register_shift_round_viz_payload"] = viz.round_viz(key, kind="3d")
                key["register_shift_round_viz_z_payload"] = viz.round_viz(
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
                reg_rnds = (Pipeline.RegisterShiftRoundConvert & key).fetch(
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

                from starmap import pipeline_utils

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterShiftRoundConvert,
                    "register_shift_round_convert_viz",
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
                from starmap import featurization

                coords_path = self.path("featurize_sparse_coords_path", key, PROCESSED)
                signal_path = self.path("featurize_sparse_signal_path", key, PROCESSED)

                params = (Pipeline.FeaturizeSparseParams & key).fetch1()
                minmass = params["featurize_sparse_minmass"]
                diameter_nm = params["featurize_sparse_diameter_nm"]
                separation_nm = params["featurize_sparse_separation_nm"]
                crop_nm = params["featurize_sparse_crop_nm"]

                paths_reg = (Pipeline.RegisterShiftRound & key).fetch(
                    "register_shift_round_path", order_by="acquisition_round"
                )
                data_reg = storage.read_rounds(paths_reg)
                df_coords, df_signal = featurization.extract_features_arr(
                    data_reg, minmass, diameter_nm, separation_nm, crop_nm
                )
                df_coords.attrs.setdefault("processing", []).append(params)
                df_signal.attrs.setdefault("processing", []).append(params)

                # TODO: consider writing this as a database blob
                tasks = [
                    storage.write_df(df_coords, coords_path),
                    storage.write_df(df_signal, signal_path),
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
            -> RegisterShiftRound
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

                reg_round = (Pipeline.RegisterShiftRound & key).fetch1()

                if not channel_base:  # No normalization, just re-use registration data.
                    key["normalize_round_path"] = reg_round["register_shift_round_path"]
                else:
                    path_reg = reg_round["register_shift_round_path"]
                    data_reg = storage.read_array(path_reg)
                    data_reg = selection.sel_coord(
                        data_reg, "encoding", "combinatorial"
                    )
                    from starmap import normalization

                    data_norm = normalization.normalize_arr(data_reg, channel_base)
                    path = self.path("normalize_round_path", key, PROCESSED)
                    tasks = storage.write_array(data_norm, path, PROCESSED)
                    dask.compute(tasks)

                self.insert1(key)

        @schema
        class NormalizeDone(dj.Computed):
            # TODO: Avoid needing to list all previous params here...
            definition = """
            -> Acquisition
            -> TiffStackParams
            -> PreprocessParams
            -> StitchParams
            -> RegisterStainParams
            -> RegisterCombParams
            -> RegisterFullParams
            -> RegisterShiftParams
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

                params = (Pipeline.NormalizeParams & key).fetch1()
                channel_base = params["normalize_channel_base"]
                if not channel_base:  # No normalization, just re-use registration data.
                    reg_round = (Pipeline.RegisterShiftRoundConvert & key).fetch1()
                    for suffix in ["z_path", "viz_path", "viz_z_path", "tiff_path"]:
                        key["normalize_round_convert_" + suffix] = reg_round[
                            "register_shift_round_convert_" + suffix
                        ]
                else:
                    path = (Pipeline.NormalizeRound & key).fetch1(
                        "normalize_round_path"
                    )
                    data = storage.read_array(path)
                    tasks = self.write_array_all(
                        data, "normalize_round_convert", key, layer_type="image"
                    )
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

                from starmap import pipeline_utils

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
            featurize_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["featurize_begin_ts"] = datetime.utcnow()
                from starmap import featurization

                featurize_coords_path = self.path(
                    "featurize_coords_path", key, PROCESSED
                )
                featurize_signal_path = self.path(
                    "featurize_signal_path", key, PROCESSED
                )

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
                df_coords, df_signal = featurization.extract_features_arr(
                    data_norm,
                    minmass,
                    diameter_nm,
                    separation_nm,
                    crop_nm,
                    barcode_map,
                    confidence_threshold,
                )
                df_coords.attrs.setdefault("processing", []).append(params)
                df_signal.attrs.setdefault("processing", []).append(params)

                # Need to explicitly specify a schema for an object column, otherwise pyarrow fails writing
                # when an underlying dataframe partition is empty (due to "schema mismatch").
                import pyarrow as pa

                tasks = [
                    storage.write_df(
                        df_coords,
                        featurize_coords_path,
                        schema={"confidence": pa.list_(pa.float32())},
                    ),
                    storage.write_df(df_signal, featurize_signal_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class GeneViz(dj.Computed, PathTableMixin):
            definition = """
            -> Featurize
            ---
            gene_viz_begin_ts: timestamp
            gene_viz_path: varchar(2000)
            gene_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class GeneAnnotation(dj.Part):
                definition = """
                -> GeneViz
                gene_annotation_call: varchar(200)
                ---
                gene_annotation_path: varchar(2000)
                """

            def make(self, key):
                key_orig = key.copy()

                key["gene_viz_begin_ts"] = datetime.utcnow()
                gene_viz_path = self.path("gene_viz_path", key, VIZ)

                path_coords = (Pipeline.Featurize & key).fetch1("featurize_coords_path")
                df_coords = storage.read_df(path_coords)

                round_restrict = {
                    "acquisition_round": 0
                }  # Use round 0 metadata -- all rounds should have the same metadata.

                # TODO: Once attrs are stored with dataframe, use it for resolution (rescaled) and image shape.
                # https://github.com/dask/dask/issues/6730
                resolution = (
                    Pipeline.AcquisitionRoundMetadata & key & round_restrict
                ).fetch1("acquisition_round_resolution")
                ts_params = (Pipeline.TiffStackParams & key).fetch1()
                rescale_xy = ts_params["tiff_stack_pixel_rescale_xy"]
                if rescale_xy is not None:
                    resolution = tuple(
                        resolution[0],
                        int(resolution[1] * rescale_xy),
                        int(resolution[2] * rescale_xy),
                    )

                path = (Pipeline.RegisterShiftRound & key & round_restrict).fetch1(
                    "register_shift_round_path"
                )
                data_reg_rnd = storage.read_array(path)
                shape = data_reg_rnd.shape[2:]

                barcode_map = (Pipeline.Acquisition & key).fetch1(
                    "acquisition_barcode_map"
                )
                genes = list(barcode_map.values())

                from starmap import dot_calling

                df_annotation = dot_calling.write_all_annotations(
                    df_coords, gene_viz_path, genes, resolution, shape
                )
                (df_annotation,) = dask.compute(df_annotation)

                self.insert1(key)
                self.GeneAnnotation.insert(
                    dict(key_orig, gene_annotation_call=gene, gene_annotation_path=path)
                    for gene, path in df_annotation.iteritems()
                )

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
                    Pipeline.RegisterShiftRound
                    & key
                    & {"acquisition_round": round_base}
                )
                path_reg = query.fetch1("register_shift_round_path")
                data_reg = storage.read_array(path_reg)
                data_reg = selection.sel_coord(data_reg, "encoding", stain_base)

                from starmap import segmentation_cellpose

                data = segmentation_cellpose.segment_nucleus_arr(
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

                path = self.path("nucleus_segment_path", key, PROCESSED)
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
                data = storage.read_array(path)
                tasks = self.write_array_all(
                    data, "nucleus_segment_convert", key, layer_type="segmentation"
                )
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
                    Pipeline.RegisterShiftRound
                    & key
                    & {"acquisition_round": cell_round_base}
                )
                cell_path = cell_query.fetch1("register_shift_round_path")
                cell_data_rnd = storage.read_array(cell_path)
                cell_data = selection.sel_coord(
                    cell_data_rnd, "encoding", cell_stain_base
                )

                nucleus_query = (
                    Pipeline.RegisterShiftRound
                    & key
                    & {"acquisition_round": nucleus_round_base}
                )
                nucleus_path = nucleus_query.fetch1("register_shift_round_path")
                nucleus_data_rnd = storage.read_array(nucleus_path)
                nucleus_data = selection.sel_coord(
                    nucleus_data_rnd, "encoding", nucleus_stain_base
                )

                from starmap import segmentation_cellpose

                data = segmentation_cellpose.segment_cell_arr(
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

                path = self.path("cell_segment_path", key, PROCESSED)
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
                data = storage.read_array(path)
                tasks = self.write_array_all(
                    data, "cell_segment_convert", key, layer_type="segmentation"
                )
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

                from starmap import segmentation_dilation

                data = segmentation_dilation.segment_dilation_arr(
                    data_seg, footprint_nm, iterations
                )
                data.attrs.setdefault("processing", []).append(params)

                path = self.path("cell_expand_path", key, PROCESSED)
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
                data = storage.read_array(path)
                tasks = self.write_array_all(
                    data, "cell_expand_convert", key, layer_type="segmentation"
                )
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
                from starmap import pipeline_utils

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
                from starmap import convex_hull

                diameter_um = (Pipeline.CellSegmentParams & key).fetch1("diameter_um")
                footprint_nm, iterations = (Pipeline.CellExpandParams & key).fetch1(
                    "footprint_nm", "iterations"
                )

                cell_expand_path = (Pipeline.CellExpand & key).fetch1(
                    "cell_expand_path"
                )
                cell_expand = storage.read_array(cell_expand_path)

                df_convex_hull = convex_hull.find_hulls_arr(
                    cell_expand, diameter_um, footprint_nm, iterations
                )

                # This is small-ish data, so can be can be consolidated into a few partitions.
                # df_convex_hull = df_convex_hull.repartition(npartitions=10)

                convex_hull_path = self.path("convex_hull_path", key, PROCESSED)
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

                featurize_coords_path = (Pipeline.Featurize & key).fetch1(
                    "featurize_coords_path"
                )
                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                ddf_coords = storage.read_df(featurize_coords_path)
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_hull_join = feature_segment_join.join(
                    ddf_coords, segment_arr.squeeze(["round", "channel"])
                )

                feature_segment_join_path = self.path(
                    "feature_segment_join_path", key, PROCESSED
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

                featurize_sparse_coords_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path"
                )
                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                ddf_coords = storage.read_df(featurize_sparse_coords_path)
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_join = feature_segment_join.join(
                    ddf_coords, segment_arr.squeeze(["round", "channel"])
                )

                path = self.path("feature_sparse_segment_join_path", key, PROCESSED)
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
                from starmap import analysis_carry_over

                params = (Pipeline.AnalyzeCarryOverParams & key).fetch1()
                round_start = params["analyze_carry_over_round_start"]
                round_stop = params["analyze_carry_over_round_stop"]
                channels = params["analyze_carry_over_channels"]
                min_quantile = params["analyze_carry_over_min_quantile"]
                max_quantile = params["analyze_carry_over_max_quantile"]

                coords_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path"
                )
                signal_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_signal_path"
                )
                segment_join_path = (Pipeline.FeatureSparseSegmentJoin & key).fetch1(
                    "feature_sparse_segment_join_path"
                )

                # Read dataframes into memory -- should be small (few GB).
                # TODO: Verify this will always be small.
                df_coords = storage.read_df(coords_path).compute()
                df_signal = storage.read_df(signal_path).compute()
                df_segment_join = storage.read_df(segment_join_path).compute()

                rounds = tuple(range(round_start, round_stop))

                df_filtered, df_stats, df_stats_chan = analysis_carry_over.analyze(
                    df_coords,
                    df_signal,
                    df_segment_join,
                    rounds=rounds,
                    channels=channels,
                    min_quantile=min_quantile,
                    max_quantile=max_quantile,
                )

                key["analyze_carry_over_filtered"] = storage.pd_to_bytes(df_filtered)
                key["analyze_carry_over"] = storage.pd_to_bytes(df_stats)
                key["analyze_carry_over_per_channel"] = storage.pd_to_bytes(
                    df_stats_chan
                )

                self.insert1(key)

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(30)
            ---
            analyze_levels = NULL : blob
            """

        @schema
        class Analyze(dj.Computed, PathTableMixin):
            definition = """
            -> NucleusSegment
            -> CellExpand
            -> AnalyzeParams
            ---
            analyze_begin_ts: timestamp

            analyze_signal_path: varchar(2000)
            analyze_stats_path: varchar(2000)

            analyze_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (
                    Pipeline.Processing * Pipeline.Specification
                )

            def make(self, key):
                key["analyze_begin_ts"] = datetime.utcnow()
                from starmap import analysis

                nuc_seg_path = (Pipeline.NucleusSegment & key).fetch1(
                    "nucleus_segment_path"
                )
                cell_seg_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                signal_path = self.path("analyze_signal_path", key, PROCESSED)
                stats_path = self.path("analyze_stats_path", key, PROCESSED)

                params = (Pipeline.AnalyzeParams & key).fetch1()
                analyze_levels = params["analyze_levels"]

                data_reg = read_register(key)
                data_nuc_seg = storage.read_array(nuc_seg_path)
                data_cell_seg = storage.read_array(cell_seg_path)

                df_signal, df_stats = analysis.analyze(
                    data_reg, data_nuc_seg, data_cell_seg, analyze_levels
                )
                df_signal.attrs.setdefault("processing", []).append(params)
                df_stats.attrs.setdefault("processing", []).append(params)

                tasks = [
                    storage.write_df(df_signal, signal_path),
                    storage.write_df(df_stats, stats_path),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class CorrectCarryOverParams(dj.Manual):
            definition = """
            correct_carry_over_params_name: varchar(30)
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
                from starmap import analysis_carry_over

                key["correct_carry_over_begin_ts"] = datetime.utcnow()

                ana_params = (Pipeline.AnalyzeCarryOverParams & key).fetch1()
                round_start = ana_params["analyze_carry_over_round_start"]
                round_stop = ana_params["analyze_carry_over_round_stop"]
                channels = ana_params["analyze_carry_over_channels"]
                rounds = tuple(range(round_start, round_stop))

                signal_path = (Pipeline.Analyze & key).fetch1("analyze_signal_path")
                ddf_signal = storage.read_df(signal_path)

                # TODO: Drop multi-index, which isn't really supported, and do this filtering
                # before reading into memory.
                df_signal = ddf_signal[["sum", "round", "channel"]].compute()
                sig_filt = (
                    (df_signal.index.get_level_values("kind") == "cell")
                    & (df_signal.index.get_level_values("level") == 0)
                    & (
                        df_signal["round"].isin(rounds)
                        & df_signal["channel"].isin(channels)
                    )
                )
                df_signal = df_signal[sig_filt]

                carry_over_bytes = (Pipeline.AnalyzeCarryOver & key).fetch1(
                    "analyze_carry_over"
                )
                df_carry_over = storage.bytes_to_pd(carry_over_bytes)

                carry_over_chan_bytes = (Pipeline.AnalyzeCarryOver & key).fetch1(
                    "analyze_carry_over_per_channel"
                )
                df_carry_over_chan = storage.bytes_to_pd(carry_over_chan_bytes)

                max_delta = 2
                min_frac = 0.02
                matrix, df_signal_corr = analysis_carry_over.apply_correction(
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
            -> [nullable] TiffStackParams
            -> [nullable] PreprocessParams
            -> [nullable] StitchParams
            -> [nullable] RegisterStainParams
            -> [nullable] RegisterCombParams
            -> [nullable] RegisterFullParams
            -> [nullable] RegisterShiftParams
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
