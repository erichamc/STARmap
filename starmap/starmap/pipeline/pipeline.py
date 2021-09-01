"""Datajoint pipeline schema for starmap pipeline."""
import logging
import os
import uuid
from datetime import datetime

import dask.array as da
import numpy as np

from starmap import io, storage, utils
from starmap.storage import raw_data

from . import pipeline_utils

logger = logging.getLogger(__name__)


class PipelineError(Exception):
    pass


def get_models(prefix=None):
    _, models = get_schema_and_models(prefix)
    return models


def check_full(rounds, channels):
    """Verify rounds are contiguous and all channels are in every round."""
    if rounds.size == 0:
        return

    len_rounds = len(rounds)
    len_channels = len(channels)

    if len_rounds != len_channels:
        msg = "Expecting # rounds (%d) == # channesl (%d)" % (len_rounds, len_channels)
        raise PipelineError(msg)

    unique_rounds = sorted(set(rounds))
    unique_channels = sorted(set(channels))
    if len(unique_rounds) != (unique_rounds[-1] - unique_rounds[0] + 1):
        msg = "Non-contiguous rounds: %s" % rounds
        raise PipelineError(msg)

    if len(unique_rounds) * len(unique_channels) != len_rounds:
        msg = "Missing channels in some rounds, rounds=%s channels=%s" % (
            rounds,
            channels,
        )
        raise PipelineError(msg)


def get_schema_and_models(db_name=None):
    import datajoint as dj

    if db_name is None:
        db_name = os.environ["STARMAP_DB"]
    schema = dj.schema(db_name)

    dj.config["stores"] = {
        "processing": {
            "protocol": "fsspec",
            "location": os.environ["PROCESSING_PATH"] + "/data",
        },
        "visualization": {
            "protocol": "fsspec",
            "location": os.environ["VISUALIZATION_PATH"] + "/data",
        },
    }

    class ParamsMixin:
        @property
        def key_source(self):
            return super().key_source & (Pipeline.Processing * Pipeline.Specification)

    class PathTableMixin:
        """Provides methods for creating paths unique to a db key."""

        def owned_filepath(self, column, key):
            attr = self.heading[column]
            assert attr.is_owned_filepath

            # primary_attrs = set(self.primary_key)
            # try:
            #    primary_key = {a: key[a] for a in primary_attrs}
            # except KeyError as err:
            #    raise PipelineError("key needs all primary attributes") from err
            # unique_id = uuid.UUID(dj.hash.key_hash(primary_key))
            unique_id = uuid.uuid1()

            key[column] = unique_id
            return self.external[attr.store]._make_uuid_path(unique_id)

    class ConvertTableMixin(PathTableMixin):
        """Provides methods for doing conversion of data to z-proj, tiff, and viz formats."""

        def convert_round(self, path, resolution, prefix, key, layer_type):
            arr = storage.read_array(path)
            if arr.ndim == 4:
                if layer_type == "segmentation":
                    arr_z = utils.proj(arr, axis=1, keepdims=True)
                else:
                    arr_z = arr.max(axis=1, keepdims=True)
                arr_z = arr_z.rechunk((-1, -1, 2048, 2048))
            elif arr.ndim == 3:
                if layer_type == "segmentation":
                    arr_z = utils.proj(arr, axis=0, keepdims=True)
                else:
                    arr_z = arr.max(axis=0, keepdims=True)
                arr_z = arr_z.rechunk((-1, 2048, 2048))
            else:
                raise PipelineError(
                    "Invalid #dims (only 3 or 4 supported): %d" % arr.ndim
                )
            tasks = self.write_z_proj(arr_z, resolution, prefix, key)
            tasks = tasks + self.write_viz(
                arr, arr_z, resolution, prefix, key, layer_type
            )
            utils.compute(tasks)

        def write_z_proj(self, arr_z, resolution, prefix, key):
            column_z = f"{prefix}_z_path"
            path_z = self.owned_filepath(column_z, key)
            task_z = storage.write_array(arr_z, path_z, overwrite=True)

            column_tiff = f"{prefix}_tiff_path"
            path_tiff = self.owned_filepath(column_tiff, key)
            task_tiff = storage.write_imagej_tiff(arr_z, path_tiff, resolution)
            return task_z, task_tiff

        def write_viz(self, arr, arr_z, resolution, prefix, key, layer_type):
            column = f"{prefix}_viz_path"
            path = self.owned_filepath(column, key)
            task = storage.write_cloud_volume(
                arr, resolution, path, layer_type=layer_type, overwrite=True
            )

            column_z = f"{prefix}_viz_z_path"
            path_z = self.owned_filepath(column_z, key)
            task_z = storage.write_cloud_volume(
                arr_z, resolution, path_z, layer_type=layer_type, overwrite=True
            )
            return task, task_z

    class Pipeline:
        @schema
        class DaskClusterDetails(dj.Lookup):
            definition = """
            api_token_hash: char(32)
            hostname: varchar(253)
            ---
            cluster_kind: varchar(32)
            cluster_name: char(64)
            dask_cluster_name_ts = CURRENT_TIMESTAMP : timestamp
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

            def combinatorial_encodings(self, key):
                # Encodings are not round specific, so remove round from key.
                ekey = key.copy()
                if "acquisition_round" in ekey:
                    del ekey["acquisition_round"]

                query = (self.AcquisitionRound * self.AcquisitionChannel) & ekey
                query = query & {"acquisition_round_kind": "combinatorial"}
                query = query & {"acquisition_channel_encoding": "combinatorial"}
                rounds, channels = query.fetch(
                    "acquisition_round", "acquisition_channel"
                )
                check_full(rounds, channels)
                return sorted(set(rounds)), sorted(set(channels))

            def sequential_encodings(self, key):
                # Encodings are not round specific, so remove round from key.
                ekey = key.copy()
                if "acquisition_round" in ekey:
                    del ekey["acquisition_round"]

                restrict = [
                    {"acquisition_channel_encoding": e}
                    for e in {"DAPI", "RNA", "null", "", None}
                ]
                query = (self.AcquisitionRound * self.AcquisitionChannel) & ekey
                query = query - {"acquisition_round_kind": "combinatorial"} - restrict
                rounds, channels = query.fetch(
                    "acquisition_round", "acquisition_channel"
                )
                check_full(rounds, channels)
                return sorted(set(rounds)), sorted(set(channels))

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

                def encoding_first_appearance(self, encoding):
                    query = self & {"acquisition_channel_encoding": encoding}
                    rnds, chns = query.fetch(
                        "acquisition_round",
                        "acquisition_channel",
                        order_by="acquisition_round",
                    )
                    if not len(rnds):
                        raise PipelineError(
                            "Could not find %s in table:\n%s" % (encoding, self)
                        )
                    return rnds[0], chns[0]

                def combinatorial_channels(self):
                    query = self & {"acquisition_channel_encoding": "combinatorial"}
                    return query.fetch("acquisition_channel").tolist()

                def channel_names(self):
                    def chname(fluorophore, encoding):
                        if encoding is None:
                            return fluorophore
                        if encoding == "combinatorial":
                            return f"{fluorophore}_combinatorial"
                        return encoding

                    data = self.fetch(
                        "fluorophore",
                        "acquisition_channel_encoding",
                        order_by="acquisition_channel",
                    )
                    return [chname(f, e) for f, e in zip(*data)]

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
            acquisition_round_layout: blob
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
            -> AcquisitionMetadata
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
            tiff_stack_round_path = NULL : owned_filepath@processing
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

                path = self.owned_filepath("tiff_stack_round_path", key)
                tasks = storage.ims_to_tiff_stack(
                    full_prefix, num_channels, shape, fov_len, path
                )
                utils.compute(tasks)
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

            preprocess_psf_method = NULL : varchar(30)
            preprocess_psf_wavelengths_nm = NULL : blob
            preprocess_psf_index_of_refraction = NULL : float
            preprocess_psf_numerical_aperture = NULL : float
            preprocess_psf_diameter_um = NULL : float

            preprocess_deconv_iters = NULL: int

            preprocess_bg_subtract = NULL: float

            preprocess_tophat_diameter_nm = NULL : float
            preprocess_tophat_filter_sigma_nm = NULL : float
            """

        @schema
        class Preprocess(ParamsMixin, dj.Computed):
            definition = """
            -> TiffStack
            -> PreprocessParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class PreprocessRound(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> Preprocess
            -> TiffStackRound
            ---
            preprocess_round_begin_ts: timestamp
            preprocess_round_path: owned_filepath@processing
            preprocess_round_resolution: blob

            preprocess_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["preprocess_round_begin_ts"] = datetime.utcnow()

                resolution_nm = (Pipeline.AcquisitionRoundMetadata & key).fetch1(
                    "acquisition_round_resolution"
                )
                tiff_path = (Pipeline.TiffStackRound & key).fetch1(
                    "tiff_stack_round_path"
                )
                params = (Pipeline.PreprocessParams & key).fetch1()

                psf_method = params["preprocess_psf_method"]
                psf_wavelengths_nm = params["preprocess_psf_wavelengths_nm"]
                psf_index = params["preprocess_psf_index_of_refraction"]
                psf_na = params["preprocess_psf_numerical_aperture"]
                psf_diameter_um = params["preprocess_psf_diameter_um"]

                corr_version = params["color_correction_version"]
                pixel_rescale_xy = params["preprocess_pixel_rescale_xy"]
                pixel_step_z = params["preprocess_pixel_step_z"]
                deconv_iters = params["preprocess_deconv_iters"]
                bg_subtract = params["preprocess_bg_subtract"]
                tophat_diameter_nm = params["preprocess_tophat_diameter_nm"]
                tophat_filter_sigma_nm = params["preprocess_tophat_filter_sigma_nm"]

                from starmap import reconstruction

                psf_data = reconstruction.create_theoretical_psf(
                    psf_method,
                    psf_wavelengths_nm,
                    psf_index,
                    psf_na,
                    psf_diameter_um,
                    resolution_nm,
                )

                (
                    tophat_selem,
                    tophat_filter_sigma,
                ) = reconstruction.convert_preprocess_params(
                    resolution_nm, tophat_diameter_nm, tophat_filter_sigma_nm
                )

                # Fastpath: if no preprocessing desired, then reference original tiff stacks.
                if (
                    corr_version is None
                    and pixel_rescale_xy is None
                    and pixel_step_z is None
                    and psf_data is None
                    and bg_subtract is None
                    and tophat_selem is None
                    and tophat_filter_sigma is None
                ):
                    # NOTE: Paths are stored as uuids, which datajoint will re-interpret.
                    # To extract the uuid from an existing path, it is just the last part of the path.
                    key["preprocess_round_path"] = uuid.UUID(io.basename(tiff_path))
                    key["preprocess_round_resolution"] = tuple(resolution_nm)
                    self.insert1(key)
                    return

                zoom_xy = None
                if corr_version is not None:
                    query = (
                        Pipeline.Acquisition.AcquisitionChannel()
                        * Pipeline.ColorCorrection()
                    )
                    query = query & key & {"color_correction_version": corr_version}
                    zoom_xy = query.fetch("acquisition_channel", "zoom_xy")
                    zoom_xy = dict(zip(*zoom_xy))

                deconv_channels = []
                query = Pipeline.Acquisition.AcquisitionChannel & key
                acq_channels = query.fetch(order_by="acquisition_channel")
                for acq_channel in acq_channels:
                    encoding = acq_channel["acquisition_channel_encoding"]
                    if encoding not in {"DAPI", "RNA", "", "null", None}:
                        deconv_channels.append(acq_channel["acquisition_channel"])

                path = self.owned_filepath("preprocess_round_path", key)

                tasks = reconstruction.preprocess_tiff_stack(
                    tiff_path,
                    deconv_channels,
                    path,
                    zoom_xy,
                    pixel_rescale_xy,
                    pixel_step_z,
                    bg_subtract,
                    tophat_selem,
                    tophat_filter_sigma,
                    psf_data,
                    deconv_iters,
                )
                utils.compute(tasks)

                rescale = [
                    pixel_step_z or 1,
                    pixel_rescale_xy or 1,
                    pixel_rescale_xy or 1,
                ]
                resolution_nm = np.array(resolution_nm) * rescale
                key["preprocess_round_resolution"] = tuple(resolution_nm)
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
        class Stitch(ParamsMixin, dj.Computed):
            definition = """
            -> Preprocess
            -> StitchParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> Stitch
            -> PreprocessRound
            ---
            stitch_round_begin_ts: timestamp
            stitch_round_path: owned_filepath@processing
            stitch_round_solutions_path: owned_filepath@processing

            stitch_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_round_begin_ts"] = datetime.utcnow()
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

                path = self.owned_filepath("stitch_round_path", key)
                solutions_path = self.owned_filepath("stitch_round_solutions_path", key)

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
                    shape,
                    num_channels,
                    dtype,
                    fov_len,
                    path,
                    algorithm=algorithm,
                    chunks=chunks,
                    solutions_path=solutions_path,
                    stitch_params=stitch_params,
                    overwrite=True,
                    layout=layout,
                    stitch_channel=stitch_channel,
                    num_threads=num_threads,
                    trim=trim,
                    use_gpu=use_gpu,
                )
                utils.compute(tasks)
                self.insert1(key)

        @schema
        class StitchDone(dj.Computed):
            definition = """
            -> Stitch
            ---
            stitch_final_shape: blob
            """

            class Round(dj.Part):
                definition = """
                -> StitchDone
                -> StitchRound
                """

            def make(self, key):
                num_acq = len(Pipeline.Acquisition.AcquisitionRound() & key)
                query = Pipeline.StitchRound() & key
                stitch_rnds = query.fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                stitch_rnds = list(stitch_rnds)
                if num_acq != len(stitch_rnds):
                    logger.info(
                        "Stitch still in process for %s - #acquired: %d, stitched: %s",
                        key,
                        num_acq,
                        stitch_rnds,
                    )
                    return

                paths = (Pipeline.StitchRound & key).fetch("stitch_round_path")

                shapes_trim = []
                for path in paths:
                    arr = storage.read_array(path)
                    # TODO: Remove this hard-coding that removes small edge chunks
                    # and do something more intelligent.
                    shape_trim = utils.trim_small_chunks(arr.chunks[1:], min_chunk=150)
                    shapes_trim.append(shape_trim)

                stitch_final_shape = np.min(shapes_trim, axis=0)

                orig_key = key.copy()
                key["stitch_final_shape"] = stitch_final_shape
                self.insert1(key)

                self.Round.insert(
                    [{**orig_key, "acquisition_round": rnd} for rnd in stitch_rnds]
                )

        @schema
        class StitchConvert(dj.Computed):
            definition = """
            -> Stitch
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchConvertRound(dj.Computed, ConvertTableMixin):
            definition = """
            -> StitchConvert
            -> StitchRound
            ---
            stitch_convert_round_begin_ts: timestamp

            stitch_convert_round_z_path: owned_filepath@processing
            stitch_convert_round_viz_path: owned_filepath@visualization
            stitch_convert_round_viz_z_path: owned_filepath@visualization
            stitch_convert_round_tiff_path: owned_filepath@visualization

            stitch_convert_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_convert_round_begin_ts"] = datetime.utcnow()
                path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                resolution_nm = (Pipeline.PreprocessRound & key).fetch1(
                    "preprocess_round_resolution"
                )
                prefix = "stitch_convert_round"
                self.convert_round(path, resolution_nm, prefix, key, "image")
                self.insert1(key)

        @schema
        class StitchViz(dj.Computed):
            definition = """
            -> StitchConvert
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchVizRound(dj.Computed, PathTableMixin):
            definition = """
            -> StitchViz
            -> StitchConvertRound
            ---
            stitch_viz_round_begin_ts: timestamp

            stitch_viz_round_payload: longblob
            stitch_viz_round_z_payload: longblob

            stitch_viz_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_viz_round_begin_ts"] = datetime.utcnow()
                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.StitchConvertRound,
                    Pipeline.Acquisition.AcquisitionChannel,
                    "stitch_convert_round_viz",
                )
                key["stitch_viz_round_payload"] = viz.round_viz(key, kind="3d")
                key["stitch_viz_round_z_payload"] = viz.round_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class StitchVizDone(dj.Computed):
            definition = """
            -> StitchViz
            ---
            stitch_viz_done_payload: longblob
            stitch_viz_done_z_payload: longblob
            stitch_viz_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> StitchVizDone
                -> StitchVizRound
                """

            def make(self, key):
                num_acq = len(Pipeline.Acquisition.AcquisitionRound() & key)
                query = Pipeline.StitchVizRound() & key
                stitch_viz_rnds = query.fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                stitch_viz_rnds = list(stitch_viz_rnds)
                if num_acq != len(stitch_viz_rnds):
                    logger.info(
                        "Stitch viz still in process for %s - #acquired: %d, viz complete: %s",
                        key,
                        num_acq,
                        stitch_viz_rnds,
                    )
                    return

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.StitchConvertRound,
                    Pipeline.Acquisition.AcquisitionChannel,
                    "stitch_convert_round_viz",
                )

                orig_key = key.copy()
                key["stitch_viz_done_payload"] = viz.full_viz(key, kind="3d")
                key["stitch_viz_done_z_payload"] = viz.full_viz(key, kind="zmax")
                self.insert1(key)

                self.Round.insert(
                    [{**orig_key, "acquisition_round": rnd} for rnd in stitch_viz_rnds]
                )

        @schema
        class RegisterStainParams(dj.Manual):
            definition = """
            register_stain_params_name: varchar(30)
            ---
            register_stain_upsample_factor: int
            """

        @schema
        class RegisterStain(ParamsMixin, dj.Computed):
            definition = """
            -> StitchDone
            -> RegisterStainParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterStainRound(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> RegisterStain
            -> StitchRound
            ---
            register_stain_round_begin_ts: timestamp
            register_stain_round: longblob
            register_stain_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["register_stain_round_begin_ts"] = datetime.utcnow()

                params = (Pipeline.RegisterStainParams & key).fetch1()
                upsample_factor = params["register_stain_upsample_factor"]

                acq_key = {"acquisition_name": key["acquisition_name"]}
                encoding_query = Pipeline.Acquisition.AcquisitionChannel & acq_key
                round_base, chn_base = encoding_query.encoding_first_appearance("DAPI")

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

                shape = (Pipeline.StitchDone & key).fetch1("stitch_final_shape")
                sel = (chn_base,) + tuple(slice(s) for s in shape)

                stitch_path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                data_stitch = storage.read_array(stitch_path)
                data_stitch = data_stitch[sel]

                stitch_base_path = (Pipeline.StitchRound & rnd_base_key).fetch1(
                    "stitch_round_path"
                )
                data_base = storage.read_array(stitch_base_path)
                data_base = data_base[sel]

                from starmap import registration

                shifts = registration.calculate_shifts(
                    data_base, data_stitch, upsample_factor
                )
                (shifts,) = utils.compute(shifts)

                key["register_stain_round"] = shifts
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
        class RegisterComb(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> StitchDone
            -> RegisterCombParams
            ---
            register_comb_begin_ts: timestamp
            register_comb = NULL : longblob
            register_comb_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> RegisterComb
                -> StitchRound
                """

            def make(self, key):
                orig_key = key.copy()
                key["register_comb_begin_ts"] = datetime.utcnow()

                rounds, channels = Pipeline.Acquisition().combinatorial_encodings(key)

                if len(rounds) <= 1:
                    self.insert1(key)
                    return

                restrict = [{"acquisition_round": r} for r in rounds]
                stitch_rnds, paths = (Pipeline.StitchRound & key & restrict).fetch(
                    "acquisition_round",
                    "stitch_round_path",
                    order_by="acquisition_round",
                )
                if len(paths) != len(rounds):
                    logger.info(
                        "Waiting on stitching Comb rounds: %s, # Stitched: %s",
                        rounds,
                        stitch_rnds,
                    )
                    return

                params = (Pipeline.RegisterCombParams & key).fetch1()
                # TODO: Do channel by fluorophore?
                channel_base = params["register_comb_channel_base"]
                upsample_factor = params["register_comb_upsample_factor"]

                shape = (Pipeline.StitchDone & key).fetch1("stitch_final_shape")

                sel = (slice(None), channels) + tuple(slice(s) for s in shape)
                data = storage.read_rounds(paths)
                data = data[sel]

                from starmap import registration

                shifts = registration.calculate_dot_shifts(
                    data, chn_idx=channel_base, upsample_factor=upsample_factor
                )
                (shifts,) = utils.compute(shifts)
                key["register_comb"] = shifts

                self.insert1(key)
                self.Round.insert(
                    [{**orig_key, "acquisition_round": rnd} for rnd in rounds]
                )

        @schema
        class RegisterFullParams(dj.Manual):
            definition = """
            register_full_params_name: varchar(30)
            ---
            register_full_depth: blob
            register_full_params_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class RegisterFull(ParamsMixin, dj.Computed):
            definition = """
            -> RegisterStain
            -> RegisterComb
            -> RegisterFullParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterFullRound(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> RegisterFull
            -> RegisterStainRound
            ---
            register_full_round_begin_ts: timestamp

            register_full_round_shifts: longblob
            register_full_round_path: owned_filepath@processing

            register_full_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["register_full_round_begin_ts"] = datetime.utcnow()

                params = (Pipeline.RegisterFullParams & key).fetch1()
                depth = params["register_full_depth"]

                from starmap import registration

                kind = (Pipeline.Acquisition.AcquisitionRound & key).fetch1(
                    "acquisition_round_kind"
                )

                # The stain-based shift is applied equally to all channels.
                # The copy is needed because datajoint seems to return a readonly array,
                # and downstream code will update the array.
                shifts = (Pipeline.RegisterStainRound & key).fetch1(
                    "register_stain_round"
                )
                nchannels = len(Pipeline.Acquisition.AcquisitionChannel & key)
                shifts = np.broadcast_to(shifts, (nchannels,) + shifts.shape)
                shifts = shifts.copy()

                shape = (Pipeline.StitchDone & key).fetch1("stitch_final_shape")
                sel = (slice(None),) + tuple(slice(s) for s in shape)
                stitch_path = (Pipeline.StitchRound & key).fetch1("stitch_round_path")
                data_stitch = storage.read_array(stitch_path)
                data_stitch = data_stitch[sel]

                if kind == "combinatorial":
                    # The relative shift of combinatorial channels relative to first combinatorial round.
                    shifts_comb = (Pipeline.RegisterComb & key).fetch1("register_comb")
                    if shifts_comb is not None:
                        # Combinatorial data is relative to first combinatorial round.
                        _, chns = Pipeline.Acquisition().combinatorial_encodings(key)

                        # curr_rnd = key["acquisition_round"]
                        # shifts_comb_rnd = shifts_comb[curr_rnd - rnds[0]]

                        # key_base = {**key, "acquisition_round": rnds[0]}
                        # shifts_base = (Pipeline.RegisterStainRound & key_base).fetch1(
                        #    "register_stain_round"
                        # )

                        # The combinatorial channels have a per-channel shift applied on
                        # top of their base round stain shift.  The original stain shifts is
                        # subtracted, as it is already incorporated by the shifts-base.

                        # Update the shifts for the combinatorial channels.
                        # shifts has shape (all_channels, z_chunk, y_chunk, x_chunk, shifts)
                        # shifts_comb has shape (comb_channels, z_chunk, y_chunk, x_chunk, shifts)
                        # shifts_base has shape (z_chunk, y_chunk, x_chunk, shifts)

                        ######################################################################################
                        # FIXME: The micro-registration seems to be bad.  In the test_20201028ofc200retro4v2,
                        # a "bug" lead to significantly more calls.  During the investigation, doing
                        # no correction even improved over the "correct" code.

                        # original: 262 calls
                        # no correction: ~300 calls
                        # "minor" correction (thought to be a bug): 354 calls

                        # Original:
                        # shifts[chns] = shifts_comb_rnd + shifts_base

                        # The "minor correction" based on the initial rounds of combinatorial shifts:
                        shifts[chns] = shifts[chns] + shifts_comb[0]
                        ######################################################################################

                key["register_full_round_shifts"] = shifts

                data_reg = registration.apply_shifts(data_stitch, shifts, depth)

                data_reg = data_reg.rechunk({0: -1})  # Write all channels together
                path = self.owned_filepath("register_full_round_path", key)
                tasks = storage.write_array(data_reg, path, overwrite=True)
                utils.compute(tasks)

                self.insert1(key)

        @schema
        class RegisterFullDone(dj.Computed):
            definition = """
            -> RegisterFull
            ---
            register_full_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> RegisterFullDone
                -> RegisterFullRound
                """

            def make(self, key):
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                reg_rnds = (Pipeline.RegisterFullRound & key).fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                reg_rnds = list(reg_rnds)
                if num_acq != len(reg_rnds):
                    logger.info(
                        "Registration still in process for %s - #acquired: %d, viz complete: %s",
                        key,
                        num_acq,
                        reg_rnds,
                    )
                    return
                self.insert1(key)
                self.Round.insert(
                    [{**key, "acquisition_round": rnd} for rnd in reg_rnds]
                )

        @schema
        class RegisterConvert(dj.Computed):
            definition = """
            -> RegisterFull
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterConvertRound(dj.Computed, ConvertTableMixin):
            definition = """
            -> RegisterFull
            -> RegisterFullRound
            ---
            register_convert_round_begin_ts: timestamp

            register_convert_round_z_path: owned_filepath@processing
            register_convert_round_viz_path: owned_filepath@visualization
            register_convert_round_viz_z_path: owned_filepath@visualization
            register_convert_round_tiff_path: owned_filepath@visualization

            register_convert_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["register_convert_round_begin_ts"] = datetime.utcnow()
                path = (Pipeline.RegisterFullRound & key).fetch1(
                    "register_full_round_path"
                )
                resolution_nm = (Pipeline.PreprocessRound & key).fetch1(
                    "preprocess_round_resolution"
                )
                prefix = "register_convert_round"
                self.convert_round(path, resolution_nm, prefix, key, "image")
                self.insert1(key)

        @schema
        class RegisterViz(dj.Computed):
            definition = """
            -> RegisterConvert
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class RegisterVizRound(dj.Computed):
            definition = """
            -> RegisterViz
            -> RegisterConvertRound
            ---
            register_viz_round_payload: longblob
            register_viz_round_z_payload: longblob
            """

            def make(self, key):
                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterConvertRound,
                    Pipeline.Acquisition.AcquisitionChannel,
                    "register_convert_round_viz",
                )
                key["register_viz_round_payload"] = viz.round_viz(key, kind="3d")
                key["register_viz_round_z_payload"] = viz.round_viz(key, kind="zmax")
                self.insert1(key)

        @schema
        class RegisterVizDone(dj.Computed):
            definition = """
            -> RegisterViz
            ---
            register_viz_done_payload: longblob
            register_viz_done_z_payload: longblob
            register_viz_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> RegisterVizDone
                -> RegisterVizRound
                """

            def make(self, key):
                num_acq = len(Pipeline.Acquisition.AcquisitionRound & key)
                reg_viz_rnds = (Pipeline.RegisterVizRound & key).fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                reg_viz_rnds = list(reg_viz_rnds)
                if num_acq != len(reg_viz_rnds):
                    logger.info(
                        "Registration viz still in process for %s - #acquired: %d, reg viz complete: %s",
                        key,
                        num_acq,
                        reg_viz_rnds,
                    )
                    return

                viz = pipeline_utils.MultiRoundViz(
                    Pipeline.RegisterConvertRound,
                    Pipeline.Acquisition.AcquisitionChannel,
                    "register_convert_round_viz",
                )

                orig_key = key.copy()
                key["register_viz_done_payload"] = viz.full_viz(key, kind="3d")
                key["register_viz_done_z_payload"] = viz.full_viz(key, kind="zmax")
                self.insert1(key)
                self.Round.insert(
                    [{**orig_key, "acquisition_round": rnd} for rnd in reg_viz_rnds]
                )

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
        class FeaturizeSparse(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            -> RegisterFullDone
            -> FeaturizeSparseParams
            ---
            featurize_sparse_begin_ts: timestamp
            featurize_sparse_coords_path: owned_filepath@processing
            featurize_sparse_signal_path: owned_filepath@processing
            featurize_sparse_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["featurize_sparse_begin_ts"] = datetime.utcnow()

                coords_path = self.owned_filepath("featurize_sparse_coords_path", key)
                signal_path = self.owned_filepath("featurize_sparse_signal_path", key)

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

                res_query = Pipeline.PreprocessRound & key & {"acquisition_round": 0}
                resolution_nm = res_query.fetch1("preprocess_round_resolution")

                diameter, separation, crop = featurization.convert_featurization_params(
                    resolution_nm, diameter_nm, separation_nm, crop_nm
                )

                # Filter to just the sequential rounds/channels
                rounds, channels = Pipeline.Acquisition().sequential_encodings(key)
                # Multi-dim fancy indexing does not work
                # data_reg = data_reg[rounds, channels]
                data_reg = data_reg[rounds][:, channels]

                # Turn off overlap.  It is too expensive for dask, and only
                # results in losing a few sparse dots at the chunk boundaries.
                ddf_coords, ddf_signal = featurization.featurize(
                    data_reg,
                    diameter,
                    minmass,
                    separation,
                    crop,
                    overlap=False,
                )
                # The slicing by contiguous rounds created an offset that needs to be applied.
                # The slicing by non-contiguous channels needs to be remapped.
                ddf_coords["round_detected"] = ddf_coords["round_detected"] + rounds[0]
                ddf_coords["channel_detected"] = ddf_coords["channel_detected"].map(
                    channels.__getitem__
                )
                ddf_signal["round"] = ddf_signal["round"] + rounds[0]
                ddf_signal["channel"] = ddf_signal["channel"].map(channels.__getitem__)

                ddf_coords.attrs.setdefault("processing", []).append(params)
                ddf_signal.attrs.setdefault("processing", []).append(params)

                tasks = [
                    storage.write_df(ddf_coords, coords_path, overwrite=True),
                    storage.write_df(ddf_signal, signal_path, overwrite=True),
                ]
                utils.compute(tasks)
                self.insert1(key)

        @schema
        class NormalizeParams(dj.Manual):
            definition = """
            normalize_params_name: varchar(30)
            ---
            normalize_channel_base: int
            """

        @schema
        class Normalize(ParamsMixin, dj.Computed):
            definition = """
            -> RegisterFull
            -> NormalizeParams
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class NormalizeRound(dj.Computed, PathTableMixin):
            definition = """
            -> Normalize
            -> RegisterFullRound
            ---
            normalize_round_begin_ts: timestamp
            normalize_round_path: owned_filepath@processing
            normalize_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                # Only normalize combinatorial rounds.
                return (super().key_source * Pipeline.Acquisition.AcquisitionRound) & {
                    "acquisition_round_kind": "combinatorial"
                }

            def make(self, key):
                key["normalize_round_begin_ts"] = datetime.utcnow()
                params = (Pipeline.NormalizeParams & key).fetch1()
                channel_base = params["normalize_channel_base"]

                path_reg = (Pipeline.RegisterFullRound & key).fetch1(
                    "register_full_round_path"
                )
                data = storage.read_array(path_reg)

                _, channels = Pipeline.Acquisition().combinatorial_encodings(key)
                data = data[channels]

                from starmap import featurization

                channel_ref = channels.index(channel_base)
                data_norm = featurization.normalize(data, channel_ref)

                path = self.owned_filepath("normalize_round_path", key)
                tasks = storage.write_array(data_norm, path, overwrite=True)
                utils.compute(tasks)
                self.insert1(key)

        @schema
        class NormalizeDone(dj.Computed):
            definition = """
            -> Normalize
            ---
            normalize_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> NormalizeDone
                -> NormalizeRound
                """

            def make(self, key):
                is_comb = {"acquisition_round_kind": "combinatorial"}

                comb_query = Pipeline.Acquisition.AcquisitionRound() & key & is_comb
                comb_rnds = comb_query.fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                comb_rnds = list(comb_rnds)

                norm_query = Pipeline.NormalizeRound() & key
                norm_rnds = norm_query.fetch(
                    "acquisition_round", order_by="acquisition_round"
                )
                norm_rnds = list(norm_rnds)

                if comb_rnds != norm_rnds:
                    logger.info(
                        "Normalization still in progress for %s -- combinatorial rounds: %s, normalized rounds: %s",
                        key,
                        comb_rnds,
                        norm_rnds,
                    )
                    return
                self.insert1(key)
                self.Round.insert(
                    [{**key, "acquisition_round": rnd} for rnd in comb_rnds]
                )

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
        class Featurize(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            -> NormalizeDone
            -> FeaturizeParams
            ---
            featurize_begin_ts: timestamp
            featurize_coords_path: owned_filepath@processing
            featurize_signal_path: owned_filepath@processing
            featurize_gene_path: owned_filepath@processing
            featurize_barcode_path: owned_filepath@processing
            featurize_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["featurize_begin_ts"] = datetime.utcnow()

                featurize_coords_path = self.owned_filepath(
                    "featurize_coords_path", key
                )
                featurize_signal_path = self.owned_filepath(
                    "featurize_signal_path", key
                )
                featurize_gene_path = self.owned_filepath("featurize_gene_path", key)
                featurize_barcode_path = self.owned_filepath(
                    "featurize_barcode_path", key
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

                res_query = Pipeline.PreprocessRound & key & {"acquisition_round": 0}
                resolution_nm = res_query.fetch1("preprocess_round_resolution")
                _, channels = Pipeline.Acquisition().combinatorial_encodings(key)

                # The barcode map needs to be adjusted from the raw channels numbers into
                # the combinatorial-channel numbers, which start from zero and are contiguous.
                # e.g., (0,1,2,4 -> 0,1,2,3)
                chn_map = {chan: idx for idx, chan in enumerate(channels)}
                barcode_map = {
                    tuple(chn_map[c] for c in k): v for k, v in barcode_map.items()
                }

                from starmap import featurization

                diameter, separation, crop = featurization.convert_featurization_params(
                    resolution_nm, diameter_nm, separation_nm, crop_nm
                )

                # Returns: ddf_coords, ddf_signal, ddf_gene, ddf_barcode
                result = featurization.featurize_combinatorial(
                    data_norm,
                    diameter,
                    minmass,
                    separation,
                    crop,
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
                    task = storage.write_df(ddf, path, overwrite=True)
                    tasks.append(task)

                utils.compute(tasks)
                self.insert1(key)

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(30)
            ---
            model_type = 'cyto' : enum("cyto", "nuclei")
            diameter_um: float
            filter_sigma_nm = NULL : int
            fast_mode = 0 : tinyint
            use_anisotropy = 0 : tinyint
            """

        @schema
        class NucleusSegment(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> RegisterFull
            -> NucleusSegmentParams
            ---
            nucleus_segment_begin_ts: timestamp
            nucleus_segment_path: owned_filepath@processing
            nucleus_segment_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            # This part table provides a dependency on the round of registered data
            # used in segmentation.  There should be exactly one part row for each
            # parent row.  Downstream analysis should not explicitly depend on this
            # table, and instead should depend on the parent table.
            class Round(dj.Part):
                definition = """
                -> NucleusSegment
                -> RegisterFullRound.proj(nucleus_round='acquisition_round')
                """

            def make(self, key):
                orig_key = key.copy()
                key["nucleus_segment_begin_ts"] = datetime.utcnow()

                params = (Pipeline.NucleusSegmentParams & key).fetch1()

                acq_key = {"acquisition_name": key["acquisition_name"]}
                encoding_query = Pipeline.Acquisition.AcquisitionChannel & acq_key
                nuc_rnd, nuc_chn = encoding_query.encoding_first_appearance("DAPI")

                rnd_key = {"acquisition_round": nuc_rnd}

                reg_query = Pipeline.RegisterFullRound & key & rnd_key
                if not len(reg_query):
                    logging.info("Segmentation waiting for reg: %s", rnd_key)
                    return

                model_type = params["model_type"]
                diameter_um = params["diameter_um"]
                filter_sigma_nm = params["filter_sigma_nm"]
                fast_mode = params["fast_mode"]
                use_anisotropy = params["use_anisotropy"]

                res_query = Pipeline.PreprocessRound & key & rnd_key
                resolution_nm = res_query.fetch1("preprocess_round_resolution")

                path_reg = reg_query.fetch1("register_full_round_path")
                data_reg = storage.read_array(path_reg)
                data_reg = data_reg[nuc_chn]

                from starmap import segmentation

                diameter_px, filter_sigma_px = segmentation.convert_segmentation_params(
                    resolution_nm, diameter_um, filter_sigma_nm
                )

                data = segmentation.segment_nucleus(
                    data_reg,
                    model_type,
                    diameter_px,
                    filter_sigma_px,
                    fast_mode,
                    use_anisotropy,
                )

                path = self.owned_filepath("nucleus_segment_path", key)
                tasks = storage.write_array(data, path, overwrite=True)
                utils.compute(tasks)
                self.insert1(key)
                nuc_proj_key = {"nucleus_round": nuc_rnd}
                self.Round.insert1({**orig_key, **nuc_proj_key})

        @schema
        class NucleusSegmentConvert(dj.Computed, ConvertTableMixin):
            definition = """
            -> NucleusSegment
            ---
            nucleus_segment_convert_begin_ts: timestamp

            nucleus_segment_convert_z_path: owned_filepath@processing
            nucleus_segment_convert_viz_path: owned_filepath@visualization
            nucleus_segment_convert_viz_z_path: owned_filepath@visualization
            nucleus_segment_convert_tiff_path: owned_filepath@visualization

            nucleus_segment_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["nucleus_segment_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.NucleusSegment & key).fetch1("nucleus_segment_path")

                nuc_rnd = (Pipeline.NucleusSegment.Round & key).fetch1("nucleus_round")
                res_key = {**key, "acquisition_round": nuc_rnd}

                resolution_nm = (Pipeline.PreprocessRound & res_key).fetch1(
                    "preprocess_round_resolution"
                )
                prefix = "nucleus_segment_convert"
                self.convert_round(path, resolution_nm, prefix, key, "segmentation")
                self.insert1(key)

        @schema
        class CellSegmentParams(dj.Manual):
            definition = """
            cell_segment_params_name: varchar(30)
            ---
            diameter_um: float
            filter_sigma_nm = NULL : int
            fast_mode = 0 : tinyint
            use_anisotropy = 0 : tinyint
            """

        @schema
        class CellSegment(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> RegisterFull
            -> CellSegmentParams
            ---
            cell_segment_begin_ts: timestamp
            cell_segment_path: owned_filepath@processing
            cell_segment_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            # This part table provides a dependency on the 2 rounds of registered data
            # used in segmentation.  There should be exactly one part row for each
            # parent row.  Downstream analysis should not explicitly depend on this
            # table, and instead should depend on the parent table.
            class Round(dj.Part):
                definition = """
                -> CellSegment
                -> RegisterFullRound.proj(cell_round='acquisition_round')
                -> RegisterFullRound.proj(nucleus_round='acquisition_round')
                """

            def make(self, key):
                orig_key = key.copy()
                key["cell_segment_begin_ts"] = datetime.utcnow()

                acq_key = {"acquisition_name": key["acquisition_name"]}
                enc_query = Pipeline.Acquisition.AcquisitionChannel & acq_key
                cell_rnd, cell_chn = enc_query.encoding_first_appearance("RNA")
                nuc_rnd, nuc_chn = enc_query.encoding_first_appearance("DAPI")

                cell_rnd_key = {"acquisition_round": cell_rnd}
                nuc_rnd_key = {"acquisition_round": nuc_rnd}

                cell_query = Pipeline.RegisterFullRound & key & cell_rnd_key
                if not len(cell_query):
                    logging.info("Cell seg. round not registered: %s", cell_rnd_key)
                    return

                nuc_query = Pipeline.RegisterFullRound & key & nuc_rnd_key
                if not len(nuc_query):
                    logging.info("Nuc seg. round not registered: %s", nuc_rnd_key)
                    return

                params = (Pipeline.CellSegmentParams & key).fetch1()
                diameter_um = params["diameter_um"]
                filter_sigma_nm = params["filter_sigma_nm"]
                fast_mode = params["fast_mode"]
                use_anisotropy = params["use_anisotropy"]

                cell_path = cell_query.fetch1("register_full_round_path")
                cell_data = storage.read_array(cell_path)
                cell_data = cell_data[cell_chn]

                nuc_path = nuc_query.fetch1("register_full_round_path")
                nuc_data = storage.read_array(nuc_path)
                nuc_data = nuc_data[nuc_chn]

                resolution_nm = (Pipeline.PreprocessRound & key & cell_rnd_key).fetch1(
                    "preprocess_round_resolution"
                )

                from starmap import segmentation

                diameter_px, filter_sigma_px = segmentation.convert_segmentation_params(
                    resolution_nm, diameter_um, filter_sigma_nm
                )

                data = segmentation.segment_cell(
                    cell_data,
                    nuc_data,
                    diameter_px,
                    filter_sigma_px,
                    fast_mode,
                    use_anisotropy,
                )

                path = self.owned_filepath("cell_segment_path", key)
                tasks = storage.write_array(data, path, overwrite=True)
                utils.compute(tasks)
                self.insert1(key)
                cell_proj_key = {"cell_round": cell_rnd}
                nuc_proj_key = {"nucleus_round": nuc_rnd}
                self.Round.insert1({**orig_key, **cell_proj_key, **nuc_proj_key})

        @schema
        class CellSegmentConvert(dj.Computed, ConvertTableMixin):
            definition = """
            -> CellSegment
            ---
            cell_segment_convert_begin_ts: timestamp

            cell_segment_convert_z_path: owned_filepath@processing
            cell_segment_convert_viz_path: owned_filepath@visualization
            cell_segment_convert_viz_z_path: owned_filepath@visualization
            cell_segment_convert_tiff_path: owned_filepath@visualization

            cell_segment_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["cell_segment_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.CellSegment & key).fetch1("cell_segment_path")

                cell_rnd = (Pipeline.CellSegment.Round & key).fetch1("cell_round")
                res_key = {**key, "acquisition_round": cell_rnd}
                resolution_nm = (Pipeline.PreprocessRound & res_key).fetch1(
                    "preprocess_round_resolution"
                )

                prefix = "cell_segment_convert"
                self.convert_round(path, resolution_nm, prefix, key, "segmentation")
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
        class CellExpand(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> CellSegment
            -> CellExpandParams
            ---
            cell_expand_begin_ts: timestamp
            cell_expand_path: owned_filepath@processing
            cell_expand_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["cell_expand_begin_ts"] = datetime.utcnow()

                params = (Pipeline.CellExpandParams & key).fetch1()
                footprint_nm = params["footprint_nm"]
                iterations = params["iterations"]

                cell_rnd = (Pipeline.CellSegment.Round & key).fetch1("cell_round")
                res_key = {**key, "acquisition_round": cell_rnd}
                resolution_nm = (Pipeline.PreprocessRound & res_key).fetch1(
                    "preprocess_round_resolution"
                )

                footprint_px = tuple(
                    np.ceil(f) for f in footprint_nm / np.asarray(resolution_nm)
                )
                footprint = utils.ellipsoid(*footprint_px)

                segment_path = (Pipeline.CellSegment & key).fetch1("cell_segment_path")
                data_seg = storage.read_array(segment_path)

                from starmap import segmentation

                data = segmentation.segment_dilation(data_seg, footprint, iterations)

                path = self.owned_filepath("cell_expand_path", key)
                tasks = storage.write_array(data, path, overwrite=True)

                utils.compute(tasks)
                self.insert1(key)

        @schema
        class CellExpandConvert(dj.Computed, ConvertTableMixin):
            definition = """
            -> CellExpand
            ---
            cell_expand_convert_begin_ts: timestamp

            cell_expand_convert_z_path: owned_filepath@processing
            cell_expand_convert_viz_path: owned_filepath@visualization
            cell_expand_convert_viz_z_path: owned_filepath@visualization
            cell_expand_convert_tiff_path: owned_filepath@visualization

            cell_expand_convert_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["cell_expand_convert_begin_ts"] = datetime.utcnow()
                path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                cell_rnd = (Pipeline.CellSegment.Round & key).fetch1("cell_round")
                res_key = {**key, "acquisition_round": cell_rnd}
                resolution_nm = (Pipeline.PreprocessRound & res_key).fetch1(
                    "preprocess_round_resolution"
                )

                prefix = "cell_expand_convert"
                self.convert_round(path, resolution_nm, prefix, key, "segmentation")
                self.insert1(key)

        @schema
        class SegmentViz(dj.Computed):
            definition = """
            -> NucleusSegmentConvert
            -> CellSegmentConvert
            -> CellExpandConvert
            ---
            segment_viz_payload: longblob
            segment_viz_z_payload: longblob
            segment_viz_end_ts = CURRENT_TIMESTAMP : timestamp
            """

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
            convex_hull: longblob
            convex_hull_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["convex_hull_begin_ts"] = datetime.utcnow()
                from starmap import segmentation

                query = Pipeline.CellSegmentParams & key
                diameter_um, filter_sigma_nm = query.fetch1(
                    "diameter_um", "filter_sigma_nm"
                )

                cell_rnd = (Pipeline.CellSegment.Round & key).fetch1("cell_round")
                res_key = {**key, "acquisition_round": cell_rnd}
                resolution_nm = (Pipeline.PreprocessRound & res_key).fetch1(
                    "preprocess_round_resolution"
                )

                diameter_px, _ = segmentation.convert_segmentation_params(
                    resolution_nm, diameter_um, filter_sigma_nm
                )

                footprint_nm, iterations = (Pipeline.CellExpandParams & key).fetch1(
                    "footprint_nm", "iterations"
                )

                cell_expand_path = (Pipeline.CellExpand & key).fetch1(
                    "cell_expand_path"
                )
                cell_expand = storage.read_array(cell_expand_path)

                footprint_px = iterations * np.array(
                    [np.ceil(f) for f in footprint_nm / resolution_nm]
                )
                depth = tuple(d + f for d, f in zip(diameter_px, footprint_px))

                ddf = segmentation.find_hulls(cell_expand, depth)

                # This is O(100MB), so can be brought into memory and stored in db.
                (df,) = utils.compute(ddf)

                key["convex_hull"] = storage.pd_to_bytes(df)
                self.insert1(key)

        @schema
        class FeatureSegmentJoin(dj.Computed, PathTableMixin):
            definition = """
            -> Featurize
            -> CellExpand
            ---
            feature_segment_join_begin_ts: timestamp
            feature_segment_join_path: owned_filepath@processing
            feature_segment_join_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["feature_segment_join_begin_ts"] = datetime.utcnow()

                ddf_coords_path = (Pipeline.Featurize & key).fetch1(
                    "featurize_coords_path"
                )
                ddf_coords = storage.read_df(ddf_coords_path)

                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_hull_join = feature_segment_join.join(ddf_coords, segment_arr)

                feature_segment_join_path = self.owned_filepath(
                    "feature_segment_join_path", key
                )
                tasks = storage.write_df(
                    df_hull_join, feature_segment_join_path, overwrite=True
                )
                utils.compute(tasks)
                self.insert1(key)

        @schema
        class FeatureSparseSegmentJoin(dj.Computed, PathTableMixin):
            definition = """
            -> FeaturizeSparse
            -> CellExpand
            ---
            feature_sparse_segment_join_begin_ts: timestamp
            feature_sparse_segment_join: longblob
            feature_sparse_segment_join_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["feature_sparse_segment_join_begin_ts"] = datetime.utcnow()

                ddf_coords_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path"
                )
                ddf_coords = storage.read_df(ddf_coords_path)

                segment_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")
                segment_arr = storage.read_array(segment_path)

                from starmap import feature_segment_join

                df_join = feature_segment_join.join(ddf_coords, segment_arr)
                (df_join,) = utils.compute(df_join)
                key["feature_sparse_segment_join"] = storage.pd_to_bytes(df_join)
                self.insert1(key)

        @schema
        class AnalyzeCarryOverParams(dj.Manual):
            definition = """
            analyze_carry_over_params_name: varchar(30)
            ---
            analyze_carry_over_min_quantile: float
            analyze_carry_over_max_quantile: float
            """

        @schema
        class AnalyzeCarryOver(ParamsMixin, dj.Computed, PathTableMixin):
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

            def make(self, key):
                key["analyze_carry_over_begin_ts"] = datetime.utcnow()

                params = (Pipeline.AnalyzeCarryOverParams & key).fetch1()
                min_quantile = params["analyze_carry_over_min_quantile"]
                max_quantile = params["analyze_carry_over_max_quantile"]

                df_crd_path, df_sig_path = (Pipeline.FeaturizeSparse & key).fetch1(
                    "featurize_sparse_coords_path",
                    "featurize_sparse_signal_path",
                )
                ddf_crd = storage.read_df(df_crd_path)
                ddf_sig = storage.read_df(df_sig_path)
                df_crd, df_sig = utils.compute(ddf_crd, ddf_sig)

                df_segjoin_bytes = (Pipeline.FeatureSparseSegmentJoin & key).fetch1(
                    "feature_sparse_segment_join"
                )
                df_segjoin = storage.bytes_to_pd(df_segjoin_bytes)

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
        class Analyze(ParamsMixin, dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> NucleusSegment
            -> CellExpand
            -> AnalyzeParams
            ---
            analyze_begin_ts: timestamp

            analyze_com: longblob
            analyze_signal: longblob

            analyze_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["analyze_begin_ts"] = datetime.utcnow()

                nuc_seg_path = (Pipeline.NucleusSegment & key).fetch1(
                    "nucleus_segment_path"
                )
                cell_seg_path = (Pipeline.CellExpand & key).fetch1("cell_expand_path")

                params = (Pipeline.AnalyzeParams & key).fetch1()
                bg_subtraction = params["analyse_params_bg_subtract"]

                register_paths = (Pipeline.RegisterFullRound & key).fetch(
                    "register_full_round_path", order_by="acquisition_round"
                )

                data_nuc_seg = storage.read_array(nuc_seg_path)
                data_cell_seg = storage.read_array(cell_seg_path)

                data_reg = storage.read_rounds(register_paths)

                # TODO: Understand data, make analysis more robust, and remove this.
                if bg_subtraction:
                    # Broadcast in channel dimension.
                    bg_subtraction = np.array(bg_subtraction)[None, :, None, None, None]
                    # Type is uint, so use where to be careful about negative values.
                    data_reg = da.where(
                        data_reg > bg_subtraction, data_reg - bg_subtraction, 0
                    )

                # Filter to just the sequential rounds/channels
                rounds, channels = Pipeline.Acquisition().sequential_encodings(key)

                # Multi-dim fancy indexing does not work
                # data_reg = data_reg[rounds, channels]
                data_reg = data_reg[rounds][:, channels]

                from starmap import quantification

                ddf_com = quantification.quantify_com(data_nuc_seg, data_cell_seg)
                ddf_signal = quantification.quantify_signal(
                    data_reg, data_nuc_seg, data_cell_seg
                )

                # Data is small, so bring into memory.
                df_com, df_sig = utils.compute(ddf_com, ddf_signal)

                # Remap the round and channels back to their original values.
                round_levels = df_sig.index.levels[df_sig.index.names.index("round")]
                df_sig.index = df_sig.index.set_levels(
                    round_levels + rounds[0], level="round"
                )

                chn_levels = df_sig.index.levels[df_sig.index.names.index("channel")]
                df_sig.index = df_sig.index.set_levels(
                    chn_levels.map(channels.__getitem__),
                    level="channel",
                )

                df_com.sort_index(inplace=True)
                df_sig.sort_index(inplace=True)

                df_com.attrs.setdefault("processing", []).append(params)
                df_sig.attrs.setdefault("processing", []).append(params)

                key["analyze_com"] = storage.pd_to_bytes(df_com)
                key["analyze_signal"] = storage.pd_to_bytes(df_sig)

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
        class CorrectCarryOver(ParamsMixin, dj.Computed, PathTableMixin):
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

            def make(self, key):
                key["correct_carry_over_begin_ts"] = datetime.utcnow()

                params = (Pipeline.CorrectCarryOverParams & key).fetch1()
                max_delta = params["correct_carry_over_max_delta"]
                min_frac = params["correct_carry_over_min_frac"]

                df_signal_bytes = (Pipeline.Analyze & key).fetch1("analyze_signal")
                df_signal = storage.bytes_to_pd(df_signal_bytes)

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

                key["correct_carry_over_matrix"] = matrix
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
