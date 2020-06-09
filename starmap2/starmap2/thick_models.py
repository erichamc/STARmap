"""Datajoint schema for thick section starmap pipeline."""

import os
import uuid

import datajoint as dj
from starmap2 import io

dj.config['enable_python_native_blobs'] = True


class ThickModelsError(Exception):
    pass


def get_schema_from_env():
    prefix = os.environ['STARMAP_DB_PREFIX']
    processing_dir = os.environ['STARMAP_PROCESSED_DATA_PATH']
    viz_dir = os.environ['STARMAP_VIZ_DATA_PATH']
    return get_schema(prefix, processing_dir, viz_dir)


def get_schema(prefix, processing_dir, viz_dir):
    db_name = f'{prefix}_thick'
    schema = dj.schema(db_name)

    class ThickModels:
        @schema
        class Acquisition(dj.Manual):
            definition = """
            acquisition_name: varchar(32)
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
        class Stitch(dj.Manual):
            definition = """
            -> Acquisition
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class StitchRound(dj.Manual):
            definition = """
            -> Stitch
            stitch_round: int
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'stitch_round_path': path})

        @schema
        class StitchRoundViz(dj.Manual):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2048)
            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'stitch_round_viz_path': path})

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
        class Register(dj.Manual):
            definition = """
            -> Stitch
            -> RegisterParams
            ---
            register_path: varchar(2048)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                stitch_paths = (ThickModels.StitchRound & key).fetch('stitch_round_path', order_by='stitch_round')
                num_stitch_paths = len(stitch_paths)
                num_acquisition_paths = len(ThickModels.Acquisition.AcquisitionRound & key)
                if num_stitch_paths != num_acquisition_paths:
                    raise ThickModelsError(
                        'Cannot run registration until all rounds are stitched!  acquired: %d, stitched: %d')

                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'register_path': path})

        @schema
        class RegisterViz(dj.Manual):
            definition = """
            -> Register
            ---
            register_viz_path: varchar(2048)

            register_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'register_viz_path': path})

        @schema
        class DetectVolumeParams(dj.Manual):
            definition = """
            detect_volume_params_name: varchar(32)
            ---
            round_base: int
            stain_base: varchar(256)
            """

        @schema
        class DetectVolume(dj.Manual):
            definition = """
            -> Register
            -> DetectVolumeParams
            ---
            detect_volume_path: varchar(2048)

            detect_volume_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'detect_volume_path': path})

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
        class NucleusDetect(dj.Manual):
            definition = """
            -> DetectVolume
            -> NucleusDetectParams
            ---
            nucleus_detect_path: varchar(2048)

            nucleus_detect_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'nucleus_detect_path': path})

        @schema
        class NucleusDetectViz(dj.Manual):
            definition = """
            -> NucleusDetect
            ---
            nucleus_detect_viz_path: varchar(2048)

            nucleus_detect_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'nucleus_detect_viz_path': path})

        @schema
        class NucleusSegmentParams(dj.Manual):
            definition = """
            nucleus_segment_params_name: varchar(32)
            ---
            segment_filter_size = NULL: blob
            segment_gaussian_sigma = NULL: blob
            maxima_method: varchar(256)
            maxima_footprint: blob
            watershed_connectivity: blob
            watershed_metric: varchar(256)
            """

        @schema
        class NucleusSegment(dj.Manual):
            definition = """
            -> NucleusDetect
            -> NucleusSegmentParams
            ---
            nucleus_segment_path: varchar(2048)

            nucleus_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'nucleus_segment_path': path})

        @schema
        class NucleusSegmentViz(dj.Manual):
            definition = """
            -> NucleusSegment
            ---
            nucleus_segment_viz_path: varchar(2048)

            nucleus_segment_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'nucleus_segment_viz_path': path})

        @schema
        class CellBodySegmentParams(dj.Manual):
            definition = """
            cell_body_segment_params_name: varchar(32)
            ---
            footprint: blob
            iterations: int
            """

        @schema
        class CellBodySegment(dj.Manual):
            definition = """
            -> NucleusSegment
            -> CellBodySegmentParams
            ---
            cell_body_segment_path: varchar(2048)

            cell_body_segment_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'cell_body_segment_path': path})

        @schema
        class CellBodySegmentViz(dj.Manual):
            definition = """
            -> CellBodySegment
            ---
            cell_body_segment_viz_path: varchar(2048)

            cell_body_segment_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'cell_body_segment_viz_path': path})

        @schema
        class AnalyzeParams(dj.Manual):
            definition = """
            analyze_params_name: varchar(32)
            """

        @schema
        class Analyze(dj.Manual):
            definition = """
            -> CellBodySegment
            -> AnalyzeParams
            ---
            analyze_path: varchar(2048)

            analyze_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'analyze_path': path})

        @classmethod
        def add_acquisition(self, name, path, schema):
            self.Acquisition.insert1(
                dict(acquisition_name=name, acquisition_path=path, acquisition_barcode_map=schema.get('barcode_map')))

            for rnd, round_info in enumerate(schema['rounds']):
                self.Acquisition.AcquisitionRound.insert1(
                    dict(acquisition_name=name, acquisition_round=rnd, acquisition_round_kind=round_info['kind']))
                for channel, channel_info in enumerate(round_info['channels']):
                    self.Acquisition.AcquisitionChannel.insert1(
                        dict(acquisition_name=name,
                             acquisition_round=rnd,
                             acquisition_channel=channel,
                             acquisition_channel_kind=channel_info.get('kind'),
                             acquisition_channel_wavelength_nm=channel_info.get('wavelength_nm'),
                             acquisition_channel_encoding=channel_info.get('encoding')))

    return schema, ThickModels
