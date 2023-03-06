"""Datajoint pipeline schema for starmap pipeline."""
import logging
import os
import uuid
from datetime import datetime

import dask.array as da
import numpy as np

from starmap import storage
from starmap.utils import os_lib, utils_lib

from . import pipeline_utils

logger = logging.getLogger(__name__)

# Do not analyze or deconv DAPI, RNA, or RFP.
# In addition, upstream code may use different designations for no-encoding.
SKIP_ENCODINGS = {"DAPI", "RNA", "RFP", "null", "empty", "", None}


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

    def encoding_first(encoding):
        acq = Pipeline.Acquisition
        query = acq.AcquisitionChannel & {"acquisition_channel_encoding": encoding}
        return acq.aggr(query, acquisition_round="min(acquisition_round)") * query

    def combinatorial_channels(key):
        query = (
            Pipeline.Acquisition.AcquisitionChannel
            & key
            & {"acquisition_channel_encoding": "combinatorial"}
        )
        channels = query.fetch("acquisition_channel")
        return sorted(set(channels))

    def sequential_encodings(key):
        comb = {"acquisition_round_kind": "combinatorial"}
        skip = [{"acquisition_channel_encoding": e} for e in SKIP_ENCODINGS]
        rnd_query = Pipeline.Acquisition.AcquisitionRound - comb
        chn_query = Pipeline.Acquisition.AcquisitionChannel - skip

        rnds, chns = ((rnd_query & key) * chn_query).fetch(
            "acquisition_round", "acquisition_channel"
        )
        check_full(rnds, chns)

        return np.unique(rnds), np.unique(chns)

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
                    arr_z = utils_lib.proj(arr, axis=1, keepdims=True)
                else:
                    arr_z = arr.max(axis=1, keepdims=True)
                arr_z = arr_z.rechunk((-1, -1, 2048, 2048))
            elif arr.ndim == 3:
                if layer_type == "segmentation":
                    arr_z = utils_lib.proj(arr, axis=0, keepdims=True)
                else:
                    arr_z = arr.max(axis=0, keepdims=True)
                arr_z = arr_z.rechunk((-1, 2048, 2048))
            else:
                raise PipelineError(
                    "Invalid #dims (only 3 or 4 supported): %d" % arr.ndim
                )
            results_z = self.write_z_proj(arr_z, resolution, prefix, key)
            results_viz = self.write_viz(
                arr, arr_z, resolution, prefix, key, layer_type
            )
            results_z, results_viz = utils_lib.compute(results_z, results_viz)
            if layer_type == "image":
                key[f"{prefix}_viz_hist"] = results_viz["hist"]
                key[f"{prefix}_viz_z_hist"] = results_viz["hist_z"]

        def write_z_proj(self, arr_z, resolution, prefix, key):
            column_z = f"{prefix}_z_path"
            path_z = self.owned_filepath(column_z, key)
            task_z = storage.write_array(arr_z, path_z, overwrite=True)

            column_tiff = f"{prefix}_tiff_path"
            path_tiff = self.owned_filepath(column_tiff, key)

            #xy_scaling = tuple(int(np.ceil(s / 2048)) for s in arr_z.shape[-2:])
            #factor = np.max(xy_scaling)
            #factors = np.ones_like(arr_z.shape)
            #factors[-2:] = [factor, factor]
            #image = rescaling.downscale_xy(arr_z, factor).astype('int16')

            #task_tiff = storage.write_imagej_tiff(image, path_tiff, tuple(resolution * factors[-3:]))
            return {"write_z": task_z}#, "write_tiff": task_tiff}

        def write_viz(self, arr, arr_z, resolution, prefix, key, layer_type):
            column = f"{prefix}_viz_path"
            path = self.owned_filepath(column, key)
            task_w, task_d, arr_hist = storage.write_cloud_volume(
                arr, resolution, path, layer_type=layer_type, overwrite=True
            )

            column_z = f"{prefix}_viz_z_path"
            path_z = self.owned_filepath(column_z, key)
            task_w_z, task_d_z, arr_hist_z = storage.write_cloud_volume(
                arr_z, resolution, path_z, layer_type=layer_type, overwrite=True
            )
            return {
                "write_cv": task_w,
                "write_cv_downsample": task_d,
                "hist": arr_hist,
                "write_cv_z": task_w_z,
                "write_cv_downsample_z": task_d_z,
                "hist_z": arr_hist_z,
            }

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
        class UpcomingWork(dj.Manual):
            definition = """
            order: int
            ---
            table_name: varchar(200)
            cluster_kind: varchar(32)
            num_jobs: int
            """

        @schema
        class Fluorophore(dj.Lookup):
            definition = """
            fluorophore: varchar(30)
            """
            contents = [["405"], ["488"], ["565"], ["594"], ["647"], ["750"]]

        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(30)
            ---
            acquisition_done_file: varchar(2000)
            acquisition_done_file_ts = CURRENT_TIMESTAMP : timestamp
            """

        # TODO: Once the following is resolved, migrate to element-lab
        # https://github.com/datajoint/datajoint-python/issues/979
        @schema
        class Acquisition(dj.Computed):
            definition = """
            -> AcquisitionDoneFile
            ---
            user: varchar(32)
            lab: varchar(24)
            location: varchar(32)
            project: varchar(32)
            protocol: varchar(16)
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

            class AcquisitionFOV(dj.Part):
                definition = """
                -> master
                fov_number : varchar(32)
                ---
                fov_basename: varchar(200)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                -> Fluorophore
                acquisition_channel_encoding = NULL: varchar(200)
                """

            def make(self, key):
                pipeline_utils.add_acquisition(Pipeline, key)

        @schema
        class AcquisitionMetadata(dj.Computed):
            definition = """
            -> Acquisition
            ---
            acquisition_wavelengths_nm = NULL : blob
            acquisition_objective_magnification = NULL : float
            acquisition_index_of_refraction = NULL : float
            acquisition_numerical_aperture = NULL : float
            """

            def make(self, key):
                acq_name, acq_path = (Pipeline.Acquisition & key).fetch1(
                    "acquisition_name", "acquisition_path"
                )
                try:
                    tiff_metadata = storage.tiff_metadata(acq_path, acq_name)
                except FileNotFoundError:
                    # Older data has no optical configuration
                    pass
                else:
                    key["acquisition_wavelengths_nm"] = tiff_metadata.wavelengths_nm
                    for md in [
                        "objective_magnification",
                        "index_of_refraction",
                        "numerical_aperture",
                    ]:
                        key[f"acquisition_{md}"] = getattr(tiff_metadata, md)

                self.insert1(key)

        @schema
        class AcquisitionRoundPrefix(dj.Computed):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2000)
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """
            def make(self, key):
                key["acquisition_round_prefix"] = pipeline_utils.get_prefix(Pipeline, key)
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
            acquisition_round_displacement = NULL : blob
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

                acq_name, acq_path = (Pipeline.Acquisition & key).fetch1(
                    "acquisition_name", "acquisition_path"
                )
                round_prefix = (Pipeline.AcquisitionRoundPrefix & key).fetch1(
                    "acquisition_round_prefix"
                )

                path = self.owned_filepath("tiff_stack_round_path", key)

                (
                    layout,
                    resolution,
                    shape,
                    num_channels,
                    dtype,
                    fov_len,
                    displacement,
                ) = (Pipeline.AcquisitionRoundMetadata & key).fetch1(
                    "acquisition_round_layout",
                    "acquisition_round_resolution",
                    "acquisition_round_shape",
                    "acquisition_round_num_channels",
                    "acquisition_round_dtype",
                    "acquisition_round_fov_len",
                    "acquisition_round_displacement",
                )

                if os_lib.exists(os_lib.join(acq_path, f"{acq_name}.imaging.json")):
                    tasks = storage.tiff_stack_prepare(
                        acq_path,
                        acq_name,
                        round_prefix,
                        layout,
                        num_channels,
                        resolution,
                        dtype,
                        displacement,
                        path,
                    )
                else:
                    full_prefix = os_lib.join(acq_path, round_prefix)

                    tasks = storage.ims_to_tiff_stack(
                        full_prefix, num_channels, shape, fov_len, path
                    )

                utils_lib.compute(tasks)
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

                from starmap.pipeline import raw_data_qa

                data = raw_data_qa.downsampled(path, prefix="raw_data_qa_round")
                fov_data = [{**primary_key, **dct} for dct in data]
                self.insert1(key)
                self.Fov.insert(fov_data)

        @schema
        class TiffStackDone(dj.Computed):
            definition = """
            -> TiffStack
            ---
            tiff_stack_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> TiffStackDone
                -> TiffStackRound
                """

            @property
            def key_source(self):
                # Only process once all rounds are fully registered.
                acq = Pipeline.Acquisition.aggr(
                    Pipeline.Acquisition.AcquisitionRound, count_acq="count(1)"
                )
                stck = Pipeline.TiffStack.aggr(
                    Pipeline.TiffStackRound, count_stck="count(1)"
                )
                restrict = acq * stck & {"count_acq=count_stck"}
                return super().key_source & restrict

            def make(self, key):
                rnds = (Pipeline.TiffStackRound & key).fetch("acquisition_round")
                self.insert1(key)
                self.Round.insert([{**key, "acquisition_round": r} for r in rnds])

        @schema
        class Stitch(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> TiffStackDone
            ---
            stitch_begin_ts: timestamp
            stitch_solution_path: owned_filepath@processing
            layout: blob
            abs_position_map: blob
            priority_bounds_map: blob

            stitch_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                key["stitch_begin_ts"] = datetime.utcnow()

                # get reference round tiff path for DAPI
                tiff_path = (Pipeline.TiffStackRound & key & encoding_first("DAPI")).fetch1(
                    "tiff_stack_round_path"
                )

                query = Pipeline.AcquisitionRoundMetadata & key & encoding_first("DAPI")
                (
                    stitch_params,
                    mdata_layout,
                    shape,
                    num_channels,
                    dtype,
                    fov_len,
                ) = query.fetch1(
                    "acquisition_round_stitch_params",
                    "acquisition_round_layout",
                    "acquisition_round_shape",
                    "acquisition_round_num_channels",
                    "acquisition_round_dtype",
                    "acquisition_round_fov_len",
                )

                solutions_path = self.owned_filepath("stitch_solution_path", key)

                fovs = (Pipeline.Acquisition.AcquisitionFOV & key).fetch(
                    "fov_number"
                )

                #params = (Pipeline.StitchParams & key).fetch1()

                algorithm = "terastitch" #params["algorithm"]
                params_layout = None #params["layout"]
                chunks = (256, 512, 512) #params["chunks"]
                num_threads = 7 #params["num_threads"]
                trim = None #params["trim"]
                use_gpu = True #params["use_gpu"]

                chn = (encoding_first("DAPI") & key).fetch1("acquisition_channel")

                layout = mdata_layout #params_layout if params_layout is not None else mdata_layout

                from starmap import stitch
                from starmap.storage import terastitcher_xml

                if len(fovs)>1:

                    # solution contains the text of placetiles.xml from TeraStitcher
                    solution = stitch.stitch_round(
                        tiff_path,
                        shape,
                        chn,
                        dtype,
                        fov_len,
                        solutions_path,
                        algorithm=algorithm,
                        chunks=chunks,
                        solutions_path=solutions_path,
                        stitch_params=stitch_params,
                        overwrite=True,
                        layout=layout,
                        stitch_channel=chn,
                        num_threads=num_threads,
                        trim=trim,
                        use_gpu=use_gpu,
                        solve_only=True
                    )
                    solution = utils_lib.compute(solution)[0]
                    layout = terastitcher_xml.extract_layout(solution, is_tif=True)
                    key["layout"] = np.squeeze(layout)
                    key["abs_position_map"] = terastitcher_xml.get_abs_position(solution)
                    key["priority_bounds_map"] = terastitcher_xml.get_priority_bounds(solution, layout, shape[1:])
                else:
                    key["layout"] = np.array([[int(fovs[0])]])
                    key["abs_position_map"] = {fovs[0]: np.array([0., 0.]).astype(np.float32)}
                    key["priority_bounds_map"] = {fovs[0]: {"top": 0, "bottom": shape[-1], "left":0, "right": shape[-1]}}

                self.insert1(key)
        
        @schema
        class RegisterChromatic(dj.Computed):
            definition = """
            -> TiffStackDone
            ---
            registerchromatic_begin_ts: timestamp
            channel_affine_transforms: blob
            """

            def make(self, key):
                key["registerchromatic_begin_ts"] = datetime.utcnow()

                rounds, encodings = (Pipeline.Acquisition.AcquisitionRound & key).fetch(
                    "acquisition_round",
                    "acquisition_round_kind",
                    order_by="acquisition_round",
                )
                num_combinatorial_rounds = list(encodings).count("combinatorial")
                
                # only do combinatorial dot-based chromatic correction
                # if more than 1 round of combinatorial
                if num_combinatorial_rounds > 1:

                    rounds, comb_round_paths = (Pipeline.TiffStackRound * Pipeline.Acquisition.AcquisitionRound
                                                & key
                                                & {"acquisition_round_kind": "combinatorial"}).fetch(
                        "acquisition_round",
                        "tiff_stack_round_path",
                        order_by="acquisition_round"
                    )
                    combinatorial_ref_round = rounds[0]

                    query = Pipeline.AcquisitionRoundMetadata & key & {"acquisition_round": combinatorial_ref_round}
                    (
                        shape,
                        dtype,
                        resolution,
                        fov_len,
                        layout,
                    ) = query.fetch1(
                        "acquisition_round_shape",
                        "acquisition_round_dtype",
                        "acquisition_round_resolution",
                        "acquisition_round_fov_len",
                        "acquisition_round_layout"
                    )

                    # Get central FOVs

                    central_fovs = utils_lib.get_central_fovs(np.array(layout))

                    comb_channels = combinatorial_channels(key)

                    dapi_ref_chn = (Pipeline.Acquisition.AcquisitionChannel()
                                    & key
                                    & {"acquisition_round": combinatorial_ref_round}
                                    & {"acquisition_channel_encoding": "DAPI"}
                    ).fetch1("acquisition_channel")

                    comb_chns, comb_fluors = (Pipeline.Acquisition.AcquisitionChannel()
                                    & key
                                    & {"acquisition_round": combinatorial_ref_round}
                                    & {"acquisition_channel_encoding": "combinatorial"}
                    ).fetch("acquisition_channel", "fluorophore")

                    comb_ref_chn = comb_chns[np.argmin(np.array([int(fluor) for fluor in comb_fluors]))]

                    # get reference round tiff path for DAPI
                    ref_tiff_path = (Pipeline.TiffStackRound
                                            & key
                                            & {"acquisition_round": combinatorial_ref_round}).fetch1(
                        "tiff_stack_round_path"
                        
                    )

                    from starmap import registration
                    transforms = registration.calculate_channel_affines(
                        central_fovs,
                        dapi_ref_chn,
                        comb_ref_chn,
                        comb_channels,
                        combinatorial_ref_round,
                        ref_tiff_path,
                        rounds,
                        comb_round_paths,
                        resolution[-1],
                        fov_len
                    )

                    transforms = utils_lib.compute(transforms)[0]
                    mean_tforms = transforms[0]
                    tforms_chans = list(mean_tforms.keys())
                    tforms_inds_len = len(mean_tforms[tforms_chans[0]])
                    for tform in transforms[1:]:
                        for c in tforms_chans:
                            for k in range(tforms_inds_len):
                                mean_tforms[c][k] += tform[c][k]
                    for c in tforms_chans:
                        for k in range(tforms_inds_len):
                            mean_tforms[c][k] /= len(transforms)

                    key["channel_affine_transforms"] = mean_tforms

                else:
                    key["channel_affine_transforms"] = None

                self.insert1(key)

        @schema
        class RegisterFOV(dj.Computed):
            definition = """
            -> TiffStackDone
            ---
            registerfov_begin_ts: timestamp
            fov_round_shifts: blob
            """

            def make(self, key):
                key["registerfov_begin_ts"] = datetime.utcnow()

                fovs = (Pipeline.Acquisition.AcquisitionFOV & key).fetch(
                    "fov_number"
                )

                rounds, round_paths = (Pipeline.TiffStackRound & key).fetch(
                        "acquisition_round",
                        "tiff_stack_round_path",
                        order_by="acquisition_round"
                    )

                ref_round, ref_path = (Pipeline.TiffStackRound & key & encoding_first("DAPI")).fetch1(
                        "acquisition_round",
                        "tiff_stack_round_path"
                    )

                dapi_ref_chn = (Pipeline.Acquisition.AcquisitionChannel()
                                    & key
                                    & {"acquisition_round": ref_round}
                                    & {"acquisition_channel_encoding": "DAPI"}
                    ).fetch1("acquisition_channel")

                fov_len = (Pipeline.AcquisitionRoundMetadata & key & {"acquisition_round": ref_round}).fetch1(
                    "acquisition_round_fov_len"
                )

                max_shift = 120.

                from starmap import registration
                fov_round_shifts = registration.calculate_orthoreg(
                    fovs,
                    ref_round,
                    ref_path,
                    dapi_ref_chn,
                    rounds,
                    round_paths,
                    fov_len,
                    max_shift
                    )
                
                fov_round_shifts = utils_lib.compute(fov_round_shifts)[0]
                key["fov_round_shifts"] = dict(zip(fovs, fov_round_shifts))
                
                self.insert1(key)
        
        @schema
        class Preprocess(dj.Computed):
            definition = """
            -> TiffStackDone
            """

            def make(self, key):
                self.insert1(key)
        # Can iterate preprocess by round (via datajoint)
        # Dask cluster parallelism over FOVs (multiple chans per worker)
        # all data is pulled in from bucket and put back to bucket
        @schema
        class PreprocessRound(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> RegisterChromatic
            -> RegisterFOV
            -> Preprocess
            -> TiffStackRound
            ---
            preprocess_round_begin_ts: timestamp
            preprocess_round_path: owned_filepath@processing
            preprocess_round_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                
                from starmap import reconstruction

                key["preprocess_round_begin_ts"] = datetime.utcnow()

                fovs = (Pipeline.Acquisition.AcquisitionFOV & key).fetch(
                    "fov_number"
                )

                fov_len, resolution_nm = (Pipeline.AcquisitionRoundMetadata & key).fetch1(
                    "acquisition_round_fov_len",
                    "acquisition_round_resolution"
                )

                round_n, tiff_path = (Pipeline.TiffStackRound & key).fetch1(
                    "acquisition_round",
                    "tiff_stack_round_path"
                )

                fov_round_shifts = (Pipeline.RegisterFOV & key).fetch1(
                    "fov_round_shifts"
                )

                channel_affine_transforms = (Pipeline.RegisterChromatic & key).fetch1(
                    "channel_affine_transforms"
                )

                filter_channels = []
                shift_channels = []
                query = Pipeline.Acquisition.AcquisitionChannel & key
                acq_channels = query.fetch(order_by="acquisition_channel")
                is_morph = "RNA" in [ch["acquisition_channel_encoding"] for ch in acq_channels]
                for acq_channel in acq_channels:
                    encoding = acq_channel["acquisition_channel_encoding"]
                    if encoding not in SKIP_ENCODINGS:
                        filter_channels.append(acq_channel["acquisition_channel"])
                    if (encoding != "DAPI") and not is_morph:
                        shift_channels.append(acq_channel["acquisition_channel"])
                    if (encoding == "RNA") and is_morph:
                        shift_channels.append(acq_channel["acquisition_channel"])
                    

                processed_path = self.owned_filepath("preprocess_round_path", key)

                tasks = reconstruction.align_and_filter(
                    fovs,
                    fov_len,
                    resolution_nm,
                    round_n,
                    tiff_path,
                    processed_path,
                    fov_round_shifts,
                    channel_affine_transforms,
                    shift_channels,
                    filter_channels
                )
                utils_lib.compute(tasks)

                self.insert1(key)

        @schema
        class PreprocessDone(dj.Computed):
            definition = """
            -> Preprocess
            ---
            preprocess_done_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            class Round(dj.Part):
                definition = """
                -> PreprocessDone
                -> PreprocessRound
                """

            @property
            def key_source(self):
                # Only process once all rounds are fully registered.
                acq = Pipeline.Acquisition.aggr(
                    Pipeline.Acquisition.AcquisitionRound, count_acq="count(1)"
                )
                prep = Pipeline.Preprocess.aggr(
                    Pipeline.PreprocessRound, count_prep="count(1)"
                )
                restrict = acq * prep & {"count_acq=count_prep"}
                return super().key_source & restrict

            def make(self, key):
                rnds = (Pipeline.PreprocessRound & key).fetch("acquisition_round")
                self.insert1(key)
                self.Round.insert([{**key, "acquisition_round": r} for r in rnds])

        @schema
        class FOVPaths(dj.Computed, PathTableMixin):
            definition = """
            -> Acquisition.AcquisitionFOV
            ---
            fov_comb_coords_path: owned_filepath@processing
            fov_seq_coords_path: owned_filepath@processing
            fov_signal_path: owned_filepath@processing
            fov_combinatorial_genes_path: owned_filepath@processing
            fov_sequential_genes_path: owned_filepath@processing
            fov_raw_signal_path: owned_filepath@processing
            fov_cyto_seg_path: owned_filepath@processing
            fov_nuc_seg_path: owned_filepath@processing
            fov_hulls_path: owned_filepath@processing
            fov_com_path: owned_filepath@processing
            fov_dot_seg_labels: owned_filepath@processing
            """

            def make(self, key):
                fov_comb_coords_path = self.owned_filepath("fov_comb_coords_path", key)
                fov_seq_coords_path = self.owned_filepath("fov_seq_coords_path", key)
                fov_signal_path = self.owned_filepath("fov_signal_path", key)
                fov_combinatorial_genes_path = self.owned_filepath("fov_combinatorial_genes_path", key)
                fov_sequential_genes_path = self.owned_filepath("fov_sequential_genes_path", key)
                fov_raw_signal_path = self.owned_filepath("fov_raw_signal_path", key)
                fov_cyto_seg_path = self.owned_filepath("fov_cyto_seg_path", key)
                fov_nuc_seg_path = self.owned_filepath("fov_nuc_seg_path", key)
                fov_hulls_path = self.owned_filepath("fov_hulls_path", key)
                fov_com_path = self.owned_filepath("fov_com_path", key)
                fov_dot_seg_labels = self.owned_filepath("fov_dot_seg_labels", key)
                self.insert1(key)

        @schema
        class FeaturizeCombinatorialFOV(dj.Computed, PathTableMixin):
            definition = """
            -> PreprocessDone
            -> Stitch
            ---
            featurize_combinatorial_begin_ts: timestamp
            global_coords: longblob
            featurize_combinatorial_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["featurize_combinatorial_begin_ts"] = datetime.utcnow()

                rounds, encodings = (Pipeline.Acquisition.AcquisitionRound & key).fetch(
                    "acquisition_round",
                    "acquisition_round_kind",
                    order_by="acquisition_round"
                )
                num_combinatorial_rounds = list(encodings).count("combinatorial")
                
                if num_combinatorial_rounds > 0:

                    rounds, comb_round_paths = (Pipeline.PreprocessRound * Pipeline.Acquisition.AcquisitionRound
                                                & key
                                                & {"acquisition_round_kind": "combinatorial"}).fetch(
                        "acquisition_round",
                        "preprocess_round_path",
                        order_by="acquisition_round"
                    )
                    combinatorial_ref_round = rounds[0]
                    combinatorial_ref_path = comb_round_paths[0]

                    query = Pipeline.AcquisitionRoundMetadata & key & {"acquisition_round": combinatorial_ref_round}
                    (
                        shape,
                        dtype,
                        resolution,
                        fov_len,
                        layout,
                    ) = query.fetch1(
                        "acquisition_round_shape",
                        "acquisition_round_dtype",
                        "acquisition_round_resolution",
                        "acquisition_round_fov_len",
                        "acquisition_round_layout"
                    )

                    (
                        priority_bounds_map,
                        abs_position_map
                    ) = (Pipeline.Stitch & key).fetch1(
                        "priority_bounds_map",
                        "abs_position_map"
                    )

                    comb_channels = combinatorial_channels(key)

                    fovs, fov_coords_paths, fov_signal_paths = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_comb_coords_path",
                        "fov_signal_path"
                    )

                    # hardcoding these structuring parameters in for now
                    diameter = np.hstack([5, (np.array([500, 500])/resolution[1:]).astype(np.int)])
                    separation = np.array([600,300,300])/resolution
                    minmass = [20, 50, 200, 120]
                    depth = None#np.max([diameter//2, separation], axis=0)

                    from starmap import featurization
                    
                    tasks = featurization.detect_combinatorial(
                        fovs,
                        fov_len,
                        fov_coords_paths,
                        combinatorial_ref_path,
                        comb_channels,
                        shape,
                        diameter,
                        separation,
                        minmass,
                        depth,
                        priority_bounds_map
                    )
                    (ddfs,) = utils_lib.compute(tasks)

                    # Merge detected amplicons from all FOV to global coordinates
                    # Can do this in memory since shouldn't be too large?
                    # If too big, may need separate stage/beefier machine to handle.
                    ddfs_global = []
                    for i, fov in enumerate(fovs):
                        global_ddf = ddfs[i]
                        # update local coordinates to global based on stitching
                        global_ddf.loc[:,['z', 'y', 'x']] += np.insert(abs_position_map[fov], 0, 0.)
                        ddfs_global.append(global_ddf)

                    #import dask.dataframe as dd
                    import pandas as pd
                    global_comb_coords = pd.concat(ddfs_global)#.repartition(npartitions=1)
                    #(global_comb_coords,) = utils_lib.compute(global_comb_coords)
                    key["global_coords"] = storage.pd_to_bytes(global_comb_coords)

                    crop = np.ceil(np.array([400,300,300])/resolution).astype(np.int)

                    tasks = featurization.measure_dots(
                        fovs,
                        fov_len,
                        fov_coords_paths,
                        fov_signal_paths,
                        comb_round_paths,
                        comb_channels,
                        shape,
                        dtype,
                        crop
                    )
                    utils_lib.compute(tasks)

                self.insert1(key)

        @schema
        class FeaturizeSequentialFOV(dj.Computed, PathTableMixin):
            definition = """
            -> PreprocessDone
            -> Stitch
            ---
            featurize_sequential_begin_ts: timestamp
            """
            def make(self, key):
                # TODO
                # for each sequential round
                # for each FOV / chan
                # detect dots
                # use trackpy.link with small displacement to find carryover & deduplicate
                # filter on FOV priority
                # write sequential coords / rounds

                # iterate over FOV
                # -> delayed read processed sequential round data
                # -> delayed measure signal
                # -> write signal_sequential ddf

                
                self.insert1(key)

        @schema
        class DecodeCombinatorialFOV(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> FeaturizeCombinatorialFOV
            ---
            decode_combinatorial_begin_ts: timestamp
            decode_combinatorial_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["decode_combinatorial_begin_ts"] = datetime.utcnow()

                rounds, encodings = (Pipeline.Acquisition.AcquisitionRound & key).fetch(
                    "acquisition_round",
                    "acquisition_round_kind",
                    order_by="acquisition_round"
                )
                num_combinatorial_rounds = list(encodings).count("combinatorial")
                
                if num_combinatorial_rounds > 0:

                    fovs, fov_signal_paths, fov_genes_paths = (Pipeline.FOVPaths & key).fetch(
                            "fov_number",
                            "fov_signal_path",
                            "fov_combinatorial_genes_path"
                    )

                    barcode_map = (Pipeline.Acquisition & key).fetch1("acquisition_barcode_map")
                    chn_map = {chan: idx for idx, chan in enumerate(combinatorial_channels(key))}
                    barcode_map = {
                        tuple(chn_map[c] for c in k): v for k, v in barcode_map.items()
                    }

                    from starmap import featurization

                    # sorry this is ugly, couldn't figure out how to do it properly otherwise in dask!
                    #from distributed import get_client
                    # from dask.distributed import wait
                    # import time

                    #client = get_client()
                    #workers = client.scheduler_info()['workers']
                    #logger.info(f"Found available workers: {','.join([str(w) for w in workers])}")

                    # nworkers = len(workers)
                    # assigned_workers = 0
                    # tasks = []
                    # todos = []
                    # for i in range(len(fovs)):
                    #    if assigned_workers == nworkers:
                    #        subtasks = client.submit(utils_lib.compute, tasks[slice(min(todos), max(todos)+1)])
                    #        out = utils_lib.gather(client, subtasks)
                    #        assigned_workers = 0
                    #        todos = []
                    #    worker = i % nworkers
                    #    args = (fov_signal_paths[i],
                    #            fov_genes_paths[i],
                    #            barcode_map)
                    #    tasks.append(utils_lib.submit(client, featurization.decode_fov, args, worker))
                    #    todos.append(i)
                    #    assigned_workers += 1
                    # if todos != []:
                    #     subtasks = client.submit(utils_lib.compute, tasks[slice(min(todos), max(todos)+1)])
                    #     out = utils_lib.gather(client, subtasks)

                    #args = [(fov_signal_paths[i],
                    #         fov_genes_paths[i],
                    #         barcode_map) for i in range(len(fovs))]

                    #tasks = [client.submit(featurization.decode_fov, args, workers=worker) for arg, worker in zip(args, workers)]
                    #out = client.gather(tasks)
                    tasks = featurization.decode_amplicons(
                       fovs,
                       fov_signal_paths,
                       fov_genes_paths,
                       barcode_map
                    )
                    import dask
                    annotations = {"resources": {"GPU": 1}}
                    with dask.annotate(**annotations):
                        utils_lib.compute(tasks, optimize_graph=False)

                self.insert1(key)

        @schema
        class PrepareMorphologyFOV(dj.Computed, PathTableMixin):
            definition = """
            -> PreprocessDone
            ---
            prepare_begin_ts: timestamp
            prepare_end_ts = CURRENT_TIMESTAMP : timestamp
            """
            def make(self, key):

                key["prepare_begin_ts"] = datetime.utcnow()

                dapi_rnd, dapi_chn = (encoding_first("DAPI") & key).fetch1(
                    "acquisition_round", "acquisition_channel"
                )

                query = (encoding_first("RNA") & key)
                if len(query) != 0:
                    rna_rnd, rna_chn = query.fetch1(
                        "acquisition_round", "acquisition_channel"
                    )
                else:
                    rna_rnd, rna_chn = dapi_rnd, dapi_chn

                query = Pipeline.AcquisitionRoundMetadata & key & {"acquisition_round": dapi_rnd}
                (
                    shape,
                    fov_len,
                ) = query.fetch1(
                    "acquisition_round_shape",
                    "acquisition_round_fov_len"
                )

                query = Pipeline.TiffStackRound & key & encoding_first("DAPI")
                path_dapi = query.fetch1("tiff_stack_round_path")

                query = Pipeline.PreprocessRound & key & encoding_first("RNA")
                if len(query) != 0:
                    path_rna = query.fetch1("preprocess_round_path")
                else:
                    path_rna = path_dapi

                (
                    fovs,
                    fov_raw_signal_paths,
                ) = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_raw_signal_path",
                )

                from starmap import segmentation

                tasks = segmentation.copy_morph(
                    fovs,
                    fov_len,
                    fov_raw_signal_paths,
                    path_dapi,
                    path_rna,
                    dapi_chn,
                    rna_chn,
                    shape
                )
                utils_lib.compute(tasks)

                self.insert1(key)


        @schema
        class SegmentFOV(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> PrepareMorphologyFOV
            ---
            segment_begin_ts: timestamp
            segment_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["segment_begin_ts"] = datetime.utcnow()


                res_query = Pipeline.AcquisitionRoundMetadata & key & encoding_first("DAPI")
                resolution_nm = res_query.fetch1("acquisition_round_resolution")

                diameter_pixels= (np.array([8, 8, 8]) / (np.array(resolution_nm) * 0.001)).astype(np.int16)
                fast_mode = False#params["fast_mode"]

                (
                    fovs,
                    fov_raw_signal_paths,
                    fov_cyto_seg_path
                ) = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_raw_signal_path",
                        "fov_cyto_seg_path"
                )

                from starmap import segmentation

                tasks = segmentation.label_fovs(
                    fovs,
                    fov_raw_signal_paths,
                    fov_cyto_seg_path,
                    diameter_pixels,
                    fast_mode
                )
                utils_lib.compute(tasks)


                self.insert1(key)

        @schema
        class CenterOfMassFOV(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> SegmentFOV
            ---
            com_begin_ts: timestamp
            fov_max_ns: blob
            com_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["com_begin_ts"] = datetime.utcnow()

                (
                    fovs,
                    fov_cyto_seg_path,
                    fov_com_path,
                ) = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_cyto_seg_path",
                        "fov_com_path",
                )

                from starmap import segmentation

                seg_max_n = segmentation.center_of_mass_fovs(
                    fovs,
                    fov_cyto_seg_path,
                    fov_com_path
                )
                (seg_max_n,) = utils_lib.compute(seg_max_n)
                key["fov_max_ns"] = np.array(seg_max_n)

                self.insert1(key)

        @schema
        class ComputeHullsFOV(dj.Computed, PathTableMixin):
            definition = """
            # gpu
            -> CenterOfMassFOV
            ---
            hulls_begin_ts: timestamp
            hulls_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["hulls_begin_ts"] = datetime.utcnow()

                (
                    fovs,
                    fov_cyto_seg_path,
                    fov_hulls_path,
                ) = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_cyto_seg_path",
                        "fov_hulls_path",
                )

                seg_max_n = (Pipeline.CenterOfMassFOV & key).fetch1(
                    'fov_max_ns'
                )
                seg_max_n = np.cumsum(seg_max_n)

                from starmap import segmentation

                tasks = segmentation.hull_fovs(
                    fovs,
                    fov_cyto_seg_path,
                    fov_hulls_path,
                    seg_max_n
                )
                utils_lib.compute(tasks)

                self.insert1(key)

        @schema
        class FeatureSegmentJoin(dj.Computed, PathTableMixin):
            definition = """
            -> ComputeHullsFOV
            -> CenterOfMassFOV
            -> FeaturizeSequentialFOV
            -> FeaturizeCombinatorialFOV
            ---
            featuresegmentjoin_begin_ts: timestamp
            featuresegmentjoin_end_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):

                key["featuresegmentjoin_begin_ts"] = datetime.utcnow()

                # For each FOV segment labels
                # - relabel segments by cumsum of max_n
                # - renumber fov_com by cumsum of max_n
                # - pull features in FOV local coords
                # - Assign to segment labels, tag by fov_com count for segment
                # - Save all updated dataframes and arrays out

                (
                    fovs,
                    fov_cyto_seg_path,
                    fov_com_path,
                    fov_dot_seg_labels,
                    fov_hulls_path,
                    fov_comb_coords_path
                ) = (Pipeline.FOVPaths & key).fetch(
                        "fov_number",
                        "fov_cyto_seg_path",
                        "fov_com_path",
                        "fov_dot_seg_labels",
                        "fov_hulls_path",
                        "fov_comb_coords_path",
                        order_by="fov_number"
                )

                query = Pipeline.AcquisitionRoundMetadata & key & {"acquisition_round": 0}
                shape = query.fetch1(
                    "acquisition_round_shape",
                )

                seg_max_n = (Pipeline.CenterOfMassFOV & key).fetch1(
                    'fov_max_ns'
                )

                from starmap import featurization
                dot_seg_labels = featurization.feature_join_fovs(
                    fovs,
                    fov_cyto_seg_path,
                    fov_dot_seg_labels,
                    fov_com_path,
                    fov_hulls_path,
                    np.cumsum(seg_max_n),
                    shape,
                    fov_comb_coords_path
                )
                utils_lib.compute(dot_seg_labels)

                self.insert1(key)
        

        @schema
        class Dataset(dj.Computed, PathTableMixin):
            definition = """
            -> FeatureSegmentJoin
            -> DecodeCombinatorialFOV
            ---
            dataset_begin_ts: timestamp
            ddf_amplicon: owned_filepath@processing
            ddf_cell: owned_filepath@processing
            ddf_hull: owned_filepath@processing
            """

            def make(self, key):

                # join together data from all FOV
                (
                    fovs,
                    fov_combinatorial_genes_paths,
                    fov_sequential_genes_paths,
                    fov_raw_signal_paths,
                    fov_hulls_paths,
                    fov_com_paths,
                    fov_dot_seg_labels
                ) = (Pipeline.FOVPaths & key).fetch(
                    "fov_number",
                    "fov_combinatorial_genes_path",
                    "fov_sequential_genes_path",
                    "fov_raw_signal_path",
                    "fov_hulls_path",
                    "fov_com_path",
                    "fov_dot_seg_labels"
                )
                # output ddf_amplicon (containing amplicon id, location, mass, gene_name, probability, barcode, cell_id)
                # output ddf_cell (hull, c-o-m, volume)
                key["dataset_begin_ts"] = datetime.utcnow()

                # deduplicate fov_dot_seg_labels
                ## get all duplicates of assigned amplicon ID
                ## for duplicates, sort by hull volume and deduplicate amplicon ID keeping largest hull
                ## join back with non-duplicates
                from starmap import storage
                import dask.dataframe as dd
                import pandas as pd
                all_assignments = dd.concat([storage.read_df(dot_seg_path) for dot_seg_path in fov_dot_seg_labels]).repartition(npartitions=1)
                (all_assignments,) = utils_lib.compute(all_assignments, scheduler='processes')
                ix = all_assignments.index.duplicated(keep=False)
                # the following operation deduplicates cell segments across FOVs
                deduplicated = all_assignments[ix].sort_values("size").drop_duplicates(keep='last')
                unique_assignments = pd.concat([all_assignments[~ix], deduplicated])
                unique_assignments.segment_id = unique_assignments.segment_id.astype("Int64")
                assigned_segments = np.unique(unique_assignments["segment_id"])

                global_comb_coords = (Pipeline.FeaturizeCombinatorialFOV & key).fetch1(
                    'global_coords'
                )
                global_comb_coords = storage.bytes_to_pd(global_comb_coords)

                global_comb_coords = global_comb_coords.join(unique_assignments)
                global_comb_coords = global_comb_coords.rename(columns={'segment_id': "cell_id"})

                # join fov amplicon gene assignments
                all_decoding = dd.concat([storage.read_df(comb_gene_path) for comb_gene_path in fov_combinatorial_genes_paths]).repartition(npartitions=1)
                (all_decoding,) = utils_lib.compute(all_decoding, scheduler='processes')

                all_amplicons = global_comb_coords.join(all_decoding)

                ddf_amplicon_path = self.owned_filepath("ddf_amplicon", key)
                all_amplicons.to_parquet(ddf_amplicon_path, engine='pyarrow')
                del all_amplicons, global_comb_coords, all_assignments, all_decoding

                seg_max_n = (Pipeline.CenterOfMassFOV & key).fetch1(
                    'fov_max_ns'
                )
                seg_max_n = np.cumsum(seg_max_n)

                abs_position_map = (Pipeline.Stitch & key).fetch1(
                    "abs_position_map"
                )

                # join fov ddf_hull
                hull_list = []
                from starmap.segmentation import convex_hull
                for i,fov in enumerate(fovs):
                    hulls = storage.read_df(fov_hulls_paths[i])
                    (hulls,) = utils_lib.compute(hulls, scheduler='processes')
                    hulls.hull = hulls.hull.apply(lambda h: convex_hull.format_hull(np.stack(h) + np.hstack([0, abs_position_map[fov]]).astype(np.int32)))
                    hull_list.append(hulls)
                all_hulls = pd.concat(hull_list)
                # filter hulls with no assigned_segments
                all_hulls = all_hulls.loc[all_hulls.index.isin(assigned_segments),:]
                
                ddf_hull_path = self.owned_filepath("ddf_hull", key)
                all_hulls.to_parquet(ddf_hull_path, engine='pyarrow')
                del hull_list, all_hull

                # join fov com
                df_list = []
                for i,fov in enumerate(fovs):
                    com = storage.read_df(fov_com_paths[i])
                    (com,) = utils_lib.compute(com, scheduler='processes')
                    com.index += seg_max_n[i]
                    com.com_1 += abs_position_map[fov][0]
                    com.com_2 += abs_position_map[fov][1]
                    df_list.append(com)
                all_com = pd.concat(df_list)
                all_com = all_com.loc[assigned_segments,:]

                ddf_cell_path = self.owned_filepath("ddf_cell", key)
                all_com.to_parquet(ddf_cell_path, engine='pyarrow')

                key["ddf_amplicon"] = ddf_amplicon_path
                key["ddf_cell"] = ddf_cell_path
                key["ddf_hull"] = ddf_hull_path

                self.insert1(key)

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            """

        # Temporary extra params classes for compatibility with old webpage
        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(30)
            ---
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

            preprocess_footprint_nm = NULL : float
            preprocess_mincut = NULL : float
            """
        
        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(30)
            ---
            algorithm: varchar(200)
            layout = NULL: blob
            chunks: blob
            num_threads = NULL: int
            trim = NULL: blob
            use_gpu = NULL: tinyint
            """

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
        class RegisterStainParams(dj.Manual):
            definition = """
            register_stain_params_name: varchar(30)
            ---
            register_stain_upsample_factor: int
            """
        
        @schema
        class RegisterCombParams(dj.Manual):
            definition = """
            register_comb_params_name: varchar(30)
            ---
            register_comb_upsample_factor = NULL : int
            """
        @schema
        class RegisterFullParams(dj.Manual):
            definition = """
            register_full_params_name: varchar(30)
            ---
            register_full_depth: blob
            register_full_params_ts = CURRENT_TIMESTAMP : timestamp
            """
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
        class NormalizeParams(dj.Manual):
            definition = """
            normalize_params_name: varchar(30)
            ---
            normalize_channel_base: int
            """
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
        class CellExpandParams(dj.Manual):
            definition = """
            cell_expand_params_name: varchar(30)
            ---
            footprint_nm: int
            iterations: int
            """
        @schema
        class AnalyzeCarryOverParams(dj.Manual):
            definition = """
            analyze_carry_over_params_name: varchar(30)
            ---
            analyze_carry_over_min_quantile: float
            analyze_carry_over_max_quantile: float
            """
        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(30)
            ---
            analyse_params_bg_subtract = NULL: blob
            """
        @schema
        class CorrectCarryOverParams(dj.Manual):
            definition = """
            correct_carry_over_params_name: varchar(30)
            ---
            correct_carry_over_max_delta: int
            correct_carry_over_min_frac: float
            """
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
    return schema, Pipeline
