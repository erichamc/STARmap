from starmap2 import stitch as sm_stitch
from starmap2 import thin_metadata


class ThinPipeline:
    def __init__(self, mdata=None):
        if mdata:
            self.mdata = mdata
        else:
            self.mdata = thin_metadata.ThinMetadata.from_env()

    def add_acquisition(self, name, dirname):
        return self.mdata.acquisition_create(name, dirname)

    def add_acquisition_round(self, acq, rnd, prefix):
        return self.mdata.acquisition_round_create(acq, rnd, prefix)

    def add_stitch(self, acq, params):
        return self.mdata.stitch_create(acq, params)

    def run_stitch_round(self, stitch, rnd):
        stitch_round = self.mdata.stitch_round_create(stitch, rnd)
        sm_stitch.stitch_round(**stitch_round.stitch.params)

    def add_preprocess(self, stitch, params):
        return self.mdata.preprocess_create(stitch, params)

    def run_preprocess_round(self, preprocess, rnd):
        preprocess_round = self.mdata.preprocess_round_create(preprocess, rnd)
        return preprocess.preprocess_round(**preprocess_round.preprocess.params)

    def run_analyze(self, preprocess, register_params, normalize_params, featurize_params):
        register = self.mdata.register_create(preprocess, register_params)
        registeration.register(**register.params)
        normalize = self.mdata.normalize_create(register, normalize_params)
        normalization.normalize(**normalize.params)
        featurize = self.mdata.featurize_create(normalize, featurize_params)
        fearurization.featurize(**featurize.params)
