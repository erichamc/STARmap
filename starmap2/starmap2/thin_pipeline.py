from starmap2 import stitch_lib
from starmap2 import thin_metadata


class ThinPipelineError(Exception):
    pass


class ThinPipeline(thin_metadata.ThinMetadata):
    def stitch_round_run(self, stitch_round, overwrite=False):
        rnd_prefix = stitch_round.acquisition_round.prefix
        rnd = stitch_round.rnd
        processed_dir = stitch_round.path
        params = stitch_round.stitch.params.params
        return stitch_lib.stitch_round(rnd_prefix, rnd, processed_dir, overwrite=overwrite, **params)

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
