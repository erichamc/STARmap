"""Processing library for thin section pipeline."""
from starmap2 import stitch_lib, storage, thin_models


class ThinPipelineError(Exception):
    pass


class ThinPipeline:
    def __init__(self, models=None):
        if models is None:
            _, models = thin_models.get_schema_from_env()
        self.models = models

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

    # def register_create(self, preprocess, **params):
    #     a_rounds = [r.rnd for r in preprocess.stitch.acquisition.rounds]
    #     p_rounds = [r.rnd for r in preprocess.rounds]
    #     if a_rounds != p_rounds:
    #         raise ThinPipelineError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
    #                                 (a_rounds, p_rounds))
    #     params = RegisterParams.get_or_create(self.sess, **params)
    #     return Register.create(self.sess, preprocess=preprocess, params=params)


# def preprocess_round_run(self, preprocess, rnd):
#     preprocess_round = self.mdata.preprocess_round_create(preprocess, rnd)
#     return preprocess.preprocess_round(**preprocess_round.preprocess.params)

# def run_analyze(self, preprocess, register_params, normalize_params, featurize_params):
#     register = self.mdata.register_create(preprocess, register_params)
#     registeration.register(**register.params)
#     normalize = self.mdata.normalize_create(register, normalize_params)
#     normalization.normalize(**normalize.params)
#     featurize = self.mdata.featurize_create(normalize, featurize_params)
#     fearurization.featurize(**featurize.params)
