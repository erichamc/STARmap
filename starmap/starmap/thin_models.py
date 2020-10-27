"""Database schema for thin section StarMap pipline."""
# pylint: disable=import-outside-toplevel

import os

import dask
import datajoint as dj
import xarray as xr

from starmap.constants import PROCESSED, VIZ, OUTPUT_DIRS
from starmap import io
from starmap import raw_data
from starmap import storage
from starmap import utils
from starmap import models_utils

dj.config['enable_python_native_blobs'] = True


class ThinModelsError(Exception):
    pass


def get_models():
    _, models = get_schema_and_models()
    return models


def get_schema_and_models():
    prefix = os.environ['STARMAP_DB_PREFIX']
    return get_schema_and_models_from_args(prefix, OUTPUT_DIRS)


def get_schema_and_models_from_args(prefix, dirs):
    db_name = f'{prefix}_thin'
    schema = dj.schema(db_name)

    class ThinModelMixin(models_utils.PathTableMixin):
        _dirs = dirs

    class ThinModels:
        @schema
        class AcquisitionDoneFile(dj.Manual):
            definition = """
            acquisition_name: varchar(200)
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
                acquisition_channel_encoding: varchar(200)
                acquisition_channel_kind = NULL: varchar(200)
                acquisition_channel_wavelength_nm = NULL: int
                """

            def make(self, key):
                from starmap import pipeline_utils
                pipeline_utils.add_acquisition(ThinModels, key)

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
            acquisition_round_metadata: blob
            acquisition_round_metadata_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                from starmap import pipeline_utils
                pipeline_utils.update_metadata_key(ThinModels, key)
                self.insert1(key)

        @schema
        class TiffStackParams(dj.Manual):
            definition = """
            tiff_stack_params_name: varchar(30)
            ---
            scales_xy = NULL : blob
            """

        @schema
        class TiffStack(dj.Computed):
            definition = """
            -> Acquisition
            -> TiffStackParams
            ---
            tiff_stack_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class TiffStackRound(dj.Computed, ThinModelMixin):
            definition = """
            -> TiffStack
            -> AcquisitionRoundMetadata
            ---
            tiff_stack_round_path: varchar(2000)

            tiff_stack_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.TiffStack * ThinModels.AcquisitionRoundMetadata)

            def make(self, key):
                acq_path = (ThinModels.Acquisition & key).fetch1('acquisition_path')

                arp = (ThinModels.AcquisitionRoundPrefix & key).fetch1()
                round_prefix = arp['acquisition_round_prefix']

                full_prefix = io.join(acq_path, round_prefix)

                arm = (ThinModels.AcquisitionRoundMetadata & key).fetch1()
                metadata = raw_data.ImsMetadata(*arm['acquisition_round_metadata'])

                path = self.path('tiff_stack_round_path', key, PROCESSED)
                tasks = raw_data.ims2tiff(full_prefix, metadata, path)
                dask.compute(tasks)
                key['tiff_stack_round_path'] = path
                self.insert1(key)

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(200)
            ---
            algorithm: varchar(200)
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
            -> TiffStack
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class StitchRound(dj.Computed, ThinModelMixin):
            definition = """
            -> Stitch
            -> TiffStackRound
            ---
            stitch_round_path: varchar(2000)
            stitch_round_solutions_path: varchar(2000)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Stitch * ThinModels.TiffStackRound)

            def make(self, key):
                from starmap import stitch_lib

                rnd = key['acquisition_round']

                tiff_path = (ThinModels.TiffStackRound & key).fetch1('tiff_stack_round_path')

                arp = (ThinModels.AcquisitionRoundPrefix & key).fetch1()
                arm = (ThinModels.AcquisitionRoundMetadata & key).fetch1()

                stitch_params = arm['acquisition_round_stitch_params']
                metadata = raw_data.ImsMetadata(*arm['acquisition_round_metadata'])

                encoding_query = ThinModels.Acquisition.AcquisitionChannel & key
                encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')

                path = self.path('stitch_round_path', key, PROCESSED)
                solutions_path = self.path('stitch_round_solutions_path', key, PROCESSED)
                key['stitch_round_path'] = path
                key['stitch_round_solutions_path'] = solutions_path

                params = (ThinModels.StitchParams & key).fetch1()
                del params['stitch_params_name']

                if not params.get('layout'):
                    acq_path = (ThinModels.Acquisition & key).fetch1('acquisition_path')
                    round_prefix = arp['acquisition_round_prefix']
                    full_prefix = io.join(acq_path, round_prefix)
                    params['layout'] = raw_data.extract_layout(full_prefix)

                tasks = stitch_lib.stitch_round(tiff_path,
                                                metadata,
                                                rnd,
                                                encoding,
                                                path,
                                                solutions_path=solutions_path,
                                                stitch_params=stitch_params,
                                                overwrite=True,
                                                **params)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class StitchRoundViz(dj.Computed, ThinModelMixin):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2000)

            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """

            def make(self, key):
                in_path = (ThinModels.StitchRound & key).fetch1('stitch_round_path')
                out_path = self.path('stitch_round_viz_path', key, VIZ)
                key['stitch_round_viz_path'] = out_path
                data = storage.read_array(in_path)
                tasks = storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=True)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class PreprocessParams(dj.Manual):
            definition = """
            preprocess_params_name: varchar(30)
            ---
            deconv_psf_dirname: varchar(2000)
            deconv_depth_psf_multiplier: float
            deconv_iters: int
            tophat_selem = NULL: blob
            filter_sigma = NULL: blob
            bg_subtract = NULL: float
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
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class PreprocessRound(dj.Computed, ThinModelMixin):
            definition = """
            -> Preprocess
            -> StitchRound
            ---
            preprocess_round_path: varchar(2000)
            preprocess_round_viz_path: varchar(2000)

            preprocess_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Preprocess * ThinModels.StitchRound)

            def make(self, key):
                from starmap import preprocess

                stitch_path = (ThinModels.StitchRound & key).fetch1('stitch_round_path')

                path = self.path('preprocess_round_path', key, PROCESSED)
                viz_path = self.path('preprocess_round_viz_path', key, VIZ)
                key['preprocess_round_path'] = path
                key['preprocess_round_viz_path'] = viz_path

                params = (ThinModels.PreprocessParams & key).fetch1()
                psf_dirname = params['deconv_psf_dirname']
                del params['preprocess_params_name']
                del params['deconv_psf_dirname']
                params['tophat_selem'] = utils.ellipsoid(*params['tophat_selem'])

                data_stitch = storage.read_array(stitch_path)
                data_psf = storage.read_array(psf_dirname)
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
            normalize_params_name: varchar(30)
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
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

            def make(self, key):
                self.insert1(key)

        @schema
        class NormalizeRound(dj.Computed, ThinModelMixin):
            definition = """
            -> Normalize
            -> PreprocessRound
            ---
            normalize_round_path: varchar(2000)
            normalize_round_viz_path: varchar(2000)

            normalize_round_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Normalize * ThinModels.PreprocessRound)

            def make(self, key):
                from starmap import normalization

                path_preprocess = (ThinModels.PreprocessRound & key).fetch1('preprocess_round_path')

                norm_path = self.path('normalize_round_path', key, PROCESSED)
                viz_path = self.path('normalize_round_viz_path', key, VIZ)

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
            register_params_name: varchar(30)
            ---
            register_round_base: int
            register_channel_base: int
            register_depth: blob
            register_smooth_factor = NULL: float
            register_upsample_factor: int
            """

        @schema
        class Register(dj.Computed, ThinModelMixin):
            definition = """
            -> Normalize
            -> RegisterParams
            ---
            register_path: varchar(2000)
            register_shifts_path: varchar(2000)
            register_shifts_smooth_path: varchar(2000)
            register_viz_path: varchar(2000)

            register_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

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

                reg_path = self.path('register_path', key, PROCESSED)
                reg_shifts_path = self.path('register_shifts_path', key, PROCESSED)
                reg_shifts_smooth_path = self.path('register_shifts_smooth_path', key, PROCESSED)
                viz_path = self.path('register_viz_path', key, VIZ)

                key['register_path'] = reg_path
                key['register_shifts_path'] = reg_shifts_path
                key['register_shifts_smooth_path'] = reg_shifts_smooth_path
                key['register_viz_path'] = viz_path

                params = (ThinModels.RegisterParams & key).fetch1()
                del params['register_params_name']
                data_preprocess = xr.concat([storage.read_array(p) for p in normalize_paths], dim='round')
                data_registered, shifts_orig, shifts_smoothed = registration_dots.register(data_preprocess, **params)

                tasks = [
                    storage.write_array(data_registered, reg_path, overwrite=True),
                    storage.write_array(shifts_orig, reg_shifts_path, overwrite=True),
                    storage.write_array(shifts_smoothed, reg_shifts_smooth_path, overwrite=True),
                    storage.write_cloud_volume(data_registered, viz_path, layer_type='image', overwrite=True),
                ]
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class FeaturizeParams(dj.Manual):
            definition = """
            featurize_params_name: varchar(30)
            ---
            featurize_round_base: int
            featurize_depth: blob
            featurize_minmass: int
            featurize_diameter: blob
            featurize_separation: blob
            featurize_crop: blob
            """

        @schema
        class Featurize(dj.Computed, ThinModelMixin):
            definition = """
            -> Register
            -> FeaturizeParams
            ---
            featurize_path: varchar(2000)
            featurize_ts = CURRENT_TIMESTAMP : timestamp
            """

            @property
            def key_source(self):
                return super().key_source & (ThinModels.Processing * ThinModels.Specification)

            def make(self, key):
                from starmap import featurization

                register_path = (ThinModels.Register & key).fetch1('register_path')

                featurize_path = self.path('featurize_path', key, PROCESSED)
                key['featurize_path'] = featurize_path

                params = (ThinModels.FeaturizeParams & key).fetch1()
                del params['featurize_params_name']
                data_register = storage.read_array(register_path)
                data_featurize = featurization.extract_features(data_register, **params)
                tasks = storage.write_df(data_featurize, featurize_path)
                dask.compute(tasks)
                self.insert1(key)

        @schema
        class Specification(dj.Manual):
            definition = """
            specification_params_name: varchar(30)
            ---
            -> [nullable] TiffStackParams
            -> [nullable] StitchParams
            -> [nullable] PreprocessParams
            -> [nullable] NormalizeParams
            -> [nullable] RegisterParams
            -> [nullable] FeaturizeParams
            """

        @schema
        class Processing(dj.Manual):
            definition = """
            -> Acquisition
            -> Specification
            """

    return schema, ThinModels
