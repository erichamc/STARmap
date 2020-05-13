"""Metadata interface for thin section pipeline."""
import logging

from starmap2 import common_metadata
from starmap2 import pipeline_db
from starmap2 import stitch_lib
from starmap2.thin_models import Metadata
from starmap2.thin_models import Preprocess
from starmap2.thin_models import PreprocessParams
from starmap2.thin_models import PreprocessRound
from starmap2.thin_models import Register
from starmap2.thin_models import RegisterParams
from starmap2.thin_models import Normalize
from starmap2.thin_models import NormalizeParams
from starmap2.thin_models import Featurize
from starmap2.thin_models import FeaturizeParams

logger = logging.getLogger(__name__)


class ThinPipelineError(Exception):
    pass


class ThinPipeline(common_metadata.CommonMetadata):
    @classmethod
    def from_env(cls, create_db=False, drop_db=False):
        if create_db:
            pipeline_db.create_db(Metadata, drop=drop_db)
        sess = pipeline_db.create_session()
        return cls(sess)

    def preprocess_get(self, id_):
        return self.sess.query(Preprocess).get(id_)

    def preprocess_create(self, stitch, params):
        return Preprocess.create(self.sess, stitch=stitch, params=PreprocessParams.get_or_create(self.sess, **params))

    def preprocess_round_create(self, preprocess, rnd):
        return PreprocessRound.create(self.sess, preprocess=preprocess, rnd=rnd)

    def register_get(self, id_):
        return self.sess.query(Register).get(id_)

    def register_create(self, preprocess, params):
        a_rounds = [r.rnd for r in preprocess.stitch.acquisition.rounds]
        p_rounds = [r.rnd for r in preprocess.rounds]
        if a_rounds != p_rounds:
            raise ThinPipelineError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
                                    (a_rounds, p_rounds))
        params = RegisterParams.get_or_create(self.sess, **params)
        return Register.create(self.sess, preprocess=preprocess, params=params)

    def normalize_get(self, id_):
        return self.sess.query(Normalize).get(id_)

    def normalize_create(self, register, params):
        return Normalize.create(self.sess, register=register, params=NormalizeParams.get_or_create(self.sess, **params))

    def featurize_get(self, id_):
        return self.sess.query(Featurize).get(id_)

    def featurize_create(self, normalize, params):
        params = FeaturizeParams.get_or_create(self.sess, **params)
        return Featurize.create(self.sess, normalize=normalize, params=params)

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
