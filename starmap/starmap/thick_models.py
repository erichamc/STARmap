"""Datajoint schema for thick section starmap pipeline."""

import os

import datajoint as dj
from starmap.models_utils import PathTableMixin
from starmap import pipeline_utils

dj.config['enable_python_native_blobs'] = True


class ThickModelsError(Exception):
    pass


def get_schema_from_env():
    prefix = os.environ['STARMAP_DB_PREFIX']
    processing_dir = os.environ['STARMAP_PROCESSED_DATA_PATH']
    return get_schema(prefix, processing_dir)


def get_schema(prefix, processing_dir):
    db_name = f'{prefix}_thick'
    schema = dj.schema(db_name)

    class ThickModels:
        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(32)
            ---
            acquisition_done_file: varchar(2048)
            """

        @schema
        class Acquisition(dj.Computed):
            definition = """
            -> AcquisitionDoneFile
            ---
            acquisition_path: varchar(2048)
            acquisition_barcode_map = NULL: blob
            acquisition_ts = CURRENT_TIMESTAMP : timestamp
            """

            class AcquisitionRound(dj.Part):
                definition = """
                -> master
                acquisition_round: int
                ---
                acquisition_round_kind: varchar(256)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                acquisition_channel_encoding: varchar(256)
                acquisition_channel_kind = NULL: varchar(256)
                acquisition_channel_wavelength_nm = NULL: int
                """

        def make(self, key):
            pipeline_utils.add_acquisition(ThickModels, key)

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2048)
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(32)
            ---
            algorithm: varchar(256)
            fov = NULL: int
            layout = NULL: blob
            stitch_channel = NULL: blob
            tiff_shape = NULL: blob
            num_threads = NULL: int
            worker_tmp = NULL: varchar(2048)
            tiff_tmp = NULL: varchar(2048)
            trim_x = NULL: blob
            trim_y = NULL: blob
            trim_z = NULL: blob
            use_gpu = NULL: tinyint
            """

        @schema
        class Stitch(dj.Computed):
            definition = """
            -> Acquisition
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, PathTableMixin):
            definition = """
            -> Stitch
            -> Acquisition.AcquisitionRound
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThickModels.Stitch * ThickModels.Acquisition.AcquisitionRound)

            def make(self, key):
                for col in ['stitch_round_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class StitchRoundViz(dj.Computed, PathTableMixin):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2048)

            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'stitch_round_viz_path': self.path('stitch_round_viz_path', key)})

        @schema
        class RegisterParams(dj.Manual):
            definition = """
            register_params_name: varchar(32)
            ---
            round_base: int
            stain_base: varchar(256)
            upsample_factor: int
            depth_xy: int
            """

        @schema
        class Register(dj.Computed, PathTableMixin):
            definition = """
            -> Stitch
            -> RegisterParams
            ---
            register_path: varchar(2048)
            register_viz_path: varchar(2048)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                stitch_paths = (ThickModels.StitchRound & key).fetch('stitch_round_path', order_by='acquisition_round')
                num_stitch_paths = len(stitch_paths)
                num_acquisition_paths = len(ThickModels.Acquisition.AcquisitionRound & key)
                if num_stitch_paths != num_acquisition_paths:
                    print('Registration setup without all rounds are stitched!  acquired: %d, stitched: %d' %
                          (num_acquisition_paths, num_stitch_paths))
                for col in ['register_path', 'register_viz_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class DetectVolumeParams(dj.Manual):
            definition = """
            detect_volume_params_name: varchar(32)
            ---
            round_base: int
            stain_base: varchar(256)
            """

        @schema
        class DetectVolume(dj.Computed, PathTableMixin):
            definition = """
            -> Register
            -> DetectVolumeParams
            ---
            detect_volume_path: varchar(2048)
            detect_volume_viz_path: varchar(2048)

            detect_volume_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                for col in ['detect_volume_path', 'detect_volume_viz_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class NucleusDetectParams(dj.Manual):
            definition = """
            nucleus_detect_params_name: varchar(32)
            ---
            filter_size = NULL: blob
            gaussian_sigma = NULL: blob
            clip_sigma: blob
            hysteresis_sigma: blob
            fill_volume: int
            depth: blob
            """

        @schema
        class NucleusDetect(dj.Computed, PathTableMixin):
            definition = """
            -> DetectVolume
            -> NucleusDetectParams
            ---
            nucleus_detect_path: varchar(2048)
            nucleus_detect_viz_path: varchar(2048)

            nucleus_detect_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                for col in ['nucleus_detect_path', 'nucleus_detect_viz_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(32)
            ---
            segment_filter_size = NULL: blob
            segment_gaussian_sigma = NULL: blob
            maxima_method = NULL: varchar(255)
            maxima_footprint = NULL: blob
            watershed_connectivity = NULL: blob
            watershed_metric = NULL: varchar(255)

            model_type = NULL: enum("cyto", "nuclei")
            depth: blob
            gpu = NULL: tinyint
            net_avg = NULL: tinyint
            tile = NULL: tinyint
            model_dir = NULL: varchar(2048)
            cellprob_threshold = NULL: float
            nucleus_segment_algorithm: enum("heurestic", "cellpose")
            """

        @schema
        class NucleusSegment(dj.Computed, PathTableMixin):
            definition = """
            -> NucleusDetect
            -> NucleusSegmentParams
            ---
            nucleus_segment_path: varchar(2048)
            nucleus_segment_viz_path: varchar(2048)

            nucleus_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                for col in ['nucleus_segment_path', 'nucleus_segment_viz_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class CellBodySegmentParams(dj.Manual):
            definition = """
            cell_body_segment_params_name: varchar(32)
            ---
            footprint: blob
            iterations: int
            """

        @schema
        class CellBodySegment(dj.Computed, PathTableMixin):
            definition = """
            -> NucleusSegment
            -> CellBodySegmentParams
            ---
            cell_body_segment_path: varchar(2048)
            cell_body_segment_viz_path: varchar(2048)

            cell_body_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                for col in ['cell_body_segment_path', 'cell_body_segment_viz_path']:
                    key[col] = self.path(col, key)
                self.insert1(key)

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(32)
            """

        @schema
        class Analyze(dj.Computed, PathTableMixin):
            definition = """
            -> CellBodySegment
            -> AnalyzeParams
            ---
            analyze_path: varchar(2048)

            analyze_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'analyze_path': self.path('analyze_path', key)})

    return schema, ThickModels
