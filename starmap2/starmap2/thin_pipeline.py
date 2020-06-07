"""Processing library for thin section pipeline."""
from starmap2 import stitch_lib, storage


# raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
# fname_schema = raw_data_path.fname_schema()
# raw_schema = json.load(io.fopen(fname_schema, 'r'))
# schema = barcode.normalize_schema(raw_schema)
class ThinPipelineError(Exception):
    pass


def process_stitch_round(models, key, overwrite=False):
    rnd = key['stitch_round']
    prefix = (models.AcquisitionRoundPrefix & key & {'acquisition_round': rnd}).fetch1('acquisition_round_prefix')
    encoding_query = models.Acquisition.AcquisitionChannel & key & {'acquisition_round': rnd}
    encoding = encoding_query.fetch('acquisition_channel_encoding', order_by='acquisition_channel')
    path = (models.StitchRound & key).fetch1('stitch_round_path')
    params = (models.StitchParams & key).fetch1()
    del params['stitch_params_name']
    return stitch_lib.stitch_round(prefix, rnd, encoding, path, overwrite=overwrite, **params)


def process_stitch_round_viz(models, key, overwrite=False):
    in_path = (models.StitchRound & key).fetch1('stitch_round_path')
    out_path = (models.StitchRoundViz & key).fetch1('stitch_round_viz_path')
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
