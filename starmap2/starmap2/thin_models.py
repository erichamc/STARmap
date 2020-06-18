"""Database schema for thin pipline."""
import os

import datajoint as dj
from starmap2.models_utils import PathTableMixin

dj.config['enable_python_native_blobs'] = True


class ThinModelsError(Exception):
    pass


def get_schema_from_env():
    prefix = os.environ['STARMAP_DB_PREFIX']
    processing_dir = os.environ['STARMAP_PROCESSED_DATA_PATH']
    viz_dir = os.environ['STARMAP_VIZ_DATA_PATH']
    return get_schema(prefix, processing_dir, viz_dir)


def get_schema(prefix, processing_dir, viz_dir):
    db_name = f'{prefix}_thin'
    schema = dj.schema(db_name)

    class ThinModels:
        @schema
        class Acquisition(dj.Manual):
            definition = """
            acquisition_name: varchar(256)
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
            stitch_params_name: varchar(256)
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
        class StitchRound(dj.Manual, PathTableMixin):
            definition = """
            -> Stitch
            stitch_round: int
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'stitch_round_path': self.path(key)})

        @schema
        class StitchRoundViz(dj.Manual, PathTableMixin):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2048)
            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                self.insert1({**key, 'stitch_round_viz_path': self.path(key)})

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(32)
            ---
            deconv_psf_dirname: varchar(32)
            deconv_chunk_xy: int
            deconv_depth_psf_multiplier: float
            deconv_iters: int
            tophat_selem = NULL: blob
            filter_sigma = NULL: blob
            """

        @schema
        class Preprocess(dj.Manual):
            definition = """
            -> Stitch
            -> PreprocessParams
            ---
            prepreprocess_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class PreprocessRound(dj.Manual, PathTableMixin):
            definition = """
            -> Preprocess
            preprocess_round: int
            ---
            preprocess_round_path: varchar(2048)
            preprocess_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'preprocess_round_path': self.path(key)})

        @schema
        class PreprocessRoundViz(dj.Manual, PathTableMixin):
            definition = """
            -> PreprocessRound
            ---
            preprocess_round_viz_path: varchar(2048)

            preprocess_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                self.insert1({**key, 'preprocess_round_viz_path': self.path(key)})

        @schema
        class NormalizeParams(dj.Manual):
            definition = """
            normalize_params_name: varchar(32)
            ---
            normalize_channel_base: int
            """

        @schema
        class Normalize(dj.Manual):
            definition = """
            -> Preprocess
            -> NormalizeParams
            """

        @schema
        class NormalizeRound(dj.Manual, PathTableMixin):
            definition = """
            -> Normalize
            normalize_round: int
            ---
            normalize_round_path: varchar(2048)
            normalize_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'normalize_round_path': self.path(key)})

        @schema
        class RegisterParams(dj.Manual):
            definition = """
            register_params_name: varchar(32)
            ---
            register_round_base: int
            register_channel_base: int
            register_depth_xy: int
            register_depth_z: int
            register_smooth_factor = NULL: float
            register_upsample_factor: int
            """

        @schema
        class Register(dj.Manual, PathTableMixin):
            definition = """
            -> Normalize
            -> RegisterParams
            ---
            register_path: varchar(2048)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                normalize_paths = (ThinModels.NormalizeRound & key).fetch('normalize_round_path',
                                                                          order_by='normalize_round')
                num_normalize_paths = len(normalize_paths)
                num_acquisition_paths = len(ThinModels.Acquisition.AcquisitionRound & key)
                if num_normalize_paths != num_acquisition_paths:
                    print('Registration setup without all rounds are normalize!  acquired: %d, normalized: %d' %
                          (num_acquisition_paths, num_normalize_paths))
                self.insert1({**key, 'register_path': self.path(key)})

        @schema
        class RegisterViz(dj.Manual, PathTableMixin):
            definition = """
            -> Register
            ---
            register_viz_path: varchar(2048)

            register_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                self.insert1({**key, 'register_viz_path': self.path(key)})

        @schema
        class FeaturizeParams(dj.Manual):
            definition = """
            featurize_params_name: varchar(32)
            ---
            featurize_round_base: int
            featurize_xy_depth: int
            featurize_minmass: int
            featurize_diameter: blob
            featurize_separation: blob
            featurize_crop: blob
            """

        @schema
        class Featurize(dj.Manual, PathTableMixin):
            definition = """
            -> Register
            -> FeaturizeParams
            ---
            featurize_path: varchar(2048)
            featurize_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                self.insert1({**key, 'featurize_path': self.path(key)})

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

    return schema, ThinModels
