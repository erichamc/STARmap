"""Processing library for thin section pipeline."""
import xarray as xr

from starmap import featurization, normalization, pipeline_utils, preprocess, registration_dots, stitch_lib, storage, thin_models


class ThinPipelineError(Exception):
    pass


class ThinPipeline:
    def __init__(self, models=None):
        if models is None:
            _, models = thin_models.get_schema_from_env()
        self.models = models

    def add_acquisition(self, name, path, schema):
        return pipeline_utils.add_acquisition(self.models, name, path, schema)

    def process_stitch_round(self, key, overwrite=False):
        rnd = key['stitch_round']
        prefix_query = self.models.AcquisitionRoundPrefix & key & {'acquisition_round': rnd}
        prefix = prefix_query.fetch1('acquisition_round_prefix')
        encoding_query = self.models.Acquisition.AcquisitionChannel & key & {'acquisition_round': rnd}
        encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
        path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        params = (self.models.StitchParams & key).fetch1()
        del params['stitch_params_name']
        return stitch_lib.stitch_round(prefix, rnd, encoding, path, overwrite=overwrite, **params)

    def process_stitch_round_viz(self, key, overwrite=False):
        in_path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        out_path = (self.models.StitchRoundViz & key).fetch1('stitch_round_viz_path')
        data = storage.read_array(in_path)
        return storage.write_cloud_volume(data, out_path, layer_type='image', overwrite=overwrite)

    def process_preprocess_round(self, key, overwrite=False):
        stitch_path = (self.models.StitchRound & key).fetch1('stitch_round_path')
        path = (self.models.PreprocessRound & key).fetch1('preprocess_round_path')
        params = (self.models.PreprocessParams & key).fetch1()
        psf_dirname = params['deconv_psf_dirname']
        del params['preprocess_params_name']
        del params['deconv_psf_dirname']

        data_stitch = storage.read_array(stitch_path)
        data_psf = storage.read_psfs(psf_dirname)
        data_preprocess = preprocess.preprocess(data_stitch, data_psf, **params)
        return data_preprocess, storage.write_array(data_preprocess, path, overwrite=overwrite)

    def process_normalize_round(self, key, overwrite=False):
        path_preprocess = (self.models.PreprocessRound & key).fetch1('preprocess_round_path')
        path_normalize = (self.models.NormalizeRound & key).fetch1('normalize_path')
        params = (self.models.NormalizeParams & key).fetch1()
        del params['normalize_params_name']
        data_preprocess = storage.read_array(path_preprocess)
        data_normalize = normalization.normalize(data_preprocess, **params)
        return data_normalize, storage.write_array(data_normalize, path_normalize, overwrite=overwrite)

    def process_register(self, key, overwrite=False):
        normalize_paths = (self.models.NormalizeRound & key).fetch('normalize_round_path', order_by='normalize_round')
        path = (self.models.Register & key).fetch1('register_path')
        params = (self.models.RegsiterParams & key).fetch1()
        del params['register_params_name']
        data_preprocess = xr.concat([storage.read_array(p) for p in normalize_paths], dim='round')
        data_registered = registration_dots.register(data_preprocess, **params)
        return data_registered, storage.write_array_all(data_registered, path, overwrite=overwrite)

    def process_featurize(self, key, overwrite=False):
        path_register = (self.models.Register & key).fetch1('register_path')
        path_featurize = (self.models.Featurize & key).fetch1('featurize_path')
        params = (self.models.FeaturizeParams & key).fetch1()
        del params['featurize_params_name']
        data_register = storage.read_array(path_register)
        data_featurize = featurization.extract_features(data_register, **params)
        return data_featurize, storage.write_df(data_featurize, path_featurize, overwrite=overwrite)
