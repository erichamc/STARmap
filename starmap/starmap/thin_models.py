"""Database schema for thin section StarMap pipline."""
# pylint: disable=import-outside-toplevel

import os

import dask
import datajoint as dj
import xarray as xr

from starmap import io
from starmap import storage
from starmap import utils
from starmap.models_utils import PathTableMixin

dj.config['enable_python_native_blobs'] = True


class ThinModelsError(Exception):
    pass


def get_models():
    prefix = os.environ['STARMAP_DB_PREFIX']
    processing_dir = os.environ['STARMAP_PROCESSED_DATA_PATH']
    _, models = get_schema_and_models_from_args(prefix, processing_dir)
    return models


def get_schema_and_models_from_args(prefix, processing_dir):
    db_name = f'{prefix}_thin'
    schema = dj.schema(db_name)
    processing_dir = str(processing_dir)

    class ThinModels:
        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(256)
            ---
            acquisition_done_file: varchar(2048)
            acquisition_done_file_ts = CURRENT_TIMESTAMP : timestamp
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
                from starmap import pipeline_utils
                pipeline_utils.add_acquisition(ThinModels, key)

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            # NOTE: Same key as Acquisition.AcquisitionRound, but not a ForeignKey which would be
            #       "-> Acquisition.AcquisitionRound".  When setting up a dataset outside a normal
            #       pipeline, it is possible for a round done file to appear before an acquisition
            #       done file, so table might be populated prior to AcquisitionDoneFile/Acquisition.
            definition = """
            acquisition_name: varchar(32)
            acquisition_round: int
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
            chunks: blob
            num_threads = NULL: int
            trim = NULL: blob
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

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Params)

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, PathTableMixin):
            definition = """
            -> Stitch
            -> AcquisitionRoundPrefix
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Stitch * ThinModels.AcquisitionRoundPrefix)

            def make(self, key):
                from starmap import stitch_lib
                acq_path = (ThinModels.Acquisition & key).fetch1('acquisition_path')
                prefix_query = ThinModels.AcquisitionRoundPrefix & key
                prefix = prefix_query.fetch1('acquisition_round_prefix')
                full_prefix = io.join(acq_path, prefix)
                encoding_query = ThinModels.Acquisition.AcquisitionChannel & key
                encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
                path = self.path('stitch_round_path', key)
                key['stich_round_path'] = path
                params = (ThinModels.StitchParams & key).fetch1()
                del params['stitch_params_name']
                rnd = key['acquisition_round']
                tasks = stitch_lib.stitch_round(full_prefix, rnd, encoding, path, overwrite=True, **params)
                dask.compute(tasks)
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
                in_path = (ThinModels.StitchRound & key).fetch1('stitch_round_path')
                out_path = self.path('stitch_round_viz_path', key)
                key['stitch_round_viz_path'] = out_path
                data = storage.read_array(in_path)
                tasks = storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(32)
            ---
            deconv_psf_dirname: varchar(2048)
            deconv_depth_psf_multiplier: float
            deconv_iters: int
            tophat_selem = NULL: blob
            filter_sigma = NULL: blob
            """

        @schema
        class Preprocess(dj.Computed):
            definition = """
            -> Stitch
            -> PreprocessParams
            ---
            prepreprocess_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Params)

            def make(self, key):
                self.insert1(key)

        @schema
        class PreprocessRound(dj.Computed, PathTableMixin):
            definition = """
            -> Preprocess
            -> StitchRound
            ---
            preprocess_round_path: varchar(2048)
            preprocess_round_viz_path: varchar(2048)

            preprocess_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Preprocess * ThinModels.StitchRound)

            def make(self, key):
                from starmap import preprocess

                stitch_path = (ThinModels.StitchRound & key).fetch1('stitch_round_path')

                path = self.path('preprocess_round_path', key)
                viz_path = self.path('preprocess_round_viz_path', key)
                key['preprocess_round_path'] = path
                key['preprocess_round_viz_path'] = viz_path

                params = (ThinModels.PreprocessParams & key).fetch1()
                psf_dirname = params['deconv_psf_dirname']
                del params['preprocess_params_name']
                del params['deconv_psf_dirname']
                params['tophat_selem'] = utils.ellipsoid(*params['tophat_selem'])

                data_stitch = storage.read_array(stitch_path)
                data_stitch = data_stitch.unstack('volume').transpose('round', 'channel', ...)
                data_psf = storage.read_array(psf_dirname, name='psf')
                data_preprocess = preprocess.preprocess(data_stitch, data_psf, **params)
                tasks = [
                    storage.write_array(data_preprocess, path, overwrite=True),
                    storage.write_cloud_volume(data_preprocess, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class NormalizeParams(dj.Manual):
            definition = """
            normalize_params_name: varchar(32)
            ---
            normalize_channel_base: int
            """

        @schema
        class Normalize(dj.Computed):
            definition = """
            -> Preprocess
            -> NormalizeParams
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Params)

            def make(self, key):
                self.insert1(key)

        @schema
        class NormalizeRound(dj.Computed, PathTableMixin):
            definition = """
            -> Normalize
            -> PreprocessRound
            ---
            normalize_round_path: varchar(2048)
            normalize_round_viz_path: varchar(2048)

            normalize_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Normalize * ThinModels.PreprocessRound)

            def make(self, key):
                from starmap import normalization

                path_preprocess = (ThinModels.PreprocessRound & key).fetch1('preprocess_round_path')

                norm_path = self.path('normalize_round_path', key)
                viz_path = self.path('normalize_round_viz_path', key)

                key['normalize_round_path'] = norm_path
                key['normalize_round_viz_path'] = viz_path

                params = (ThinModels.NormalizeParams & key).fetch1()
                del params['normalize_params_name']
                data_preprocess = storage.read_array(path_preprocess)
                data_normalize = normalization.normalize(data_preprocess, **params)

                tasks = [
                    storage.write_array(data_normalize, norm_path, overwrite=True),
                    storage.write_cloud_volume(data_normalize, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class RegisterParams(dj.Manual):
            definition = """
            register_params_name: varchar(32)
            ---
            register_round_base: int
            register_channel_base: int
            register_depth: blob
            register_smooth_factor = NULL: float
            register_upsample_factor: int
            """

        @schema
        class Register(dj.Computed, PathTableMixin):
            definition = """
            -> Normalize
            -> RegisterParams
            ---
            register_path: varchar(2048)
            register_viz_path: varchar(2048)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Params)

            def make(self, key):
                from starmap import registration_dots

                normalize_paths = (ThinModels.NormalizeRound & key).fetch('normalize_round_path',
                                                                          order_by='acquisition_round')
                num_normalize_paths = len(normalize_paths)
                num_acquisition_paths = len(ThinModels.Acquisition.AcquisitionRound & key)
                if num_normalize_paths != num_acquisition_paths:
                    print('Registration setup without all rounds are normalize!  acquired: %d, normalized: %d' %
                          (num_acquisition_paths, num_normalize_paths))
                    return

                normalize_paths = (ThinModels.NormalizeRound & key).fetch('normalize_round_path',
                                                                          order_by='acquisition_round')

                reg_path = self.path('register_path', key)
                viz_path = self.path('register_viz_path', key)

                key['register_path'] = reg_path
                key['register_viz_path'] = viz_path

                params = (ThinModels.RegisterParams & key).fetch1()
                del params['register_params_name']
                data_preprocess = xr.concat([storage.read_array(p) for p in normalize_paths], dim='round')
                data_registered, shifts_orig, shifts_smoothed = registration_dots.register(data_preprocess, **params)

                tasks = [
                    storage.write_array_all([data_registered, shifts_orig, shifts_smoothed], reg_path, overwrite=True),
                    storage.write_cloud_volume(data_registered, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class FeaturizeParams(dj.Manual):
            definition = """
            featurize_params_name: varchar(32)
            ---
            featurize_round_base: int
            featurize_depth: blob
            featurize_minmass: int
            featurize_diameter: blob
            featurize_separation: blob
            featurize_crop: blob
            """

        @schema
        class Featurize(dj.Computed, PathTableMixin):
            definition = """
            -> Register
            -> FeaturizeParams
            ---
            featurize_path: varchar(2048)
            featurize_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Params)

            def make(self, key):
                from starmap import featurization

                register_path = (ThinModels.Register & key).fetch1('register_path')

                featurize_path = self.path('featurize_path', key)
                key['featurize_path'] = featurize_path

                params = (ThinModels.FeaturizeParams & key).fetch1()
                del params['featurize_params_name']
                data_register = storage.read_array(register_path)
                data_featurize = featurization.extract_features(data_register, **params)
                tasks = storage.write_df(data_featurize, featurize_path, overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class Params(dj.Manual):
            definition = """
            -> StitchParams
            -> PreprocessParams
            -> NormalizeParams
            -> RegisterParams
            -> FeaturizeParams
            """

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            -> Params
            """

    return schema, ThinModels
