"""Metadata interface for thin section pipeline."""
import json
import logging

from starmap2 import barcode
from starmap2 import io
from starmap2 import pipeline_db
from starmap2 import raw_data
from starmap2 import stitch_lib

from starmap2.thin_models import Acquisition
from starmap2.thin_models import AcquisitionChannel
from starmap2.thin_models import AcquisitionRound
from starmap2.thin_models import Featurize
from starmap2.thin_models import FeaturizeParams
from starmap2.thin_models import Metadata
from starmap2.thin_models import Normalize
from starmap2.thin_models import NormalizeParams
from starmap2.thin_models import Preprocess
from starmap2.thin_models import PreprocessParams
from starmap2.thin_models import PreprocessRound
from starmap2.thin_models import Register
from starmap2.thin_models import RegisterParams
from starmap2.thin_models import Stitch
from starmap2.thin_models import StitchParams
from starmap2.thin_models import StitchRound

logger = logging.getLogger(__name__)


class ThinPipelineError(Exception):
    pass


def to_dict(obj, skip_fields):
    skip_fields = set(skip_fields)
    skip_fields.add('_sa_instance_state')
    return {field: obj.__dict__[field] for field in obj.__dict__ if field not in skip_fields}


class ThinPipeline:
    def __init__(self, sess):
        self.sess = sess

    @classmethod
    def from_env(cls, db_name, create_db=False, drop_db=False):
        if create_db:
            pipeline_db.create_db(Metadata, db_name, drop=drop_db)
        sess = pipeline_db.create_session(db_name)
        return cls(sess)

    def acquisition_get(self, name):
        return self.sess.query(Acquisition).filter_by(name=name).one()

    def acquisition_list(self):
        acq_list = self.sess.query(Acquisition).all()
        return [to_dict(acq, skip_fields=['barcode_map']) for acq in acq_list]

    def acquisition_create(self, name, dirname):
        raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
        fname_schema = raw_data_path.fname_schema()
        raw_schema = json.load(io.fopen(fname_schema, 'r'))
        schema = barcode.normalize_schema(raw_schema)

        acq = Acquisition(name=name, path=dirname, barcode_map=schema.get('barcode_map'))

        for rnd, round_info in enumerate(schema['rounds']):
            acq_round = AcquisitionRound(rnd=rnd, type_=round_info['type'])

            for channel, channel_info in enumerate(round_info['channels']):
                acq_channel = AcquisitionChannel(channel=channel,
                                                 type_=channel_info['type'],
                                                 wavelength_nm=channel_info.get('wavelength_nm'),
                                                 encoding=channel_info.get('encoding'))
                acq_round.channels.append(acq_channel)
            acq.rounds.append(acq_round)
        self.sess.add(acq)
        self.sess.commit()
        logger.info('Created acquisition "%s" with id=%i', name, acq.id_)
        return acq

    def acquisition_round_add_prefix(self, acquisition, rnd, prefix):
        acq_round = acquisition.get_round(rnd)
        assert acq_round.prefix is None, 'Cannot overwrite existing prefix'
        acq_round.prefix = io.join(acquisition.path, prefix)
        self.sess.add(acq_round)
        self.sess.commit()
        logger.info('Created acquisition round "%s", %i with id=%i', acquisition.name, rnd, acq_round.id_)
        return acq_round

    def stitch_get(self, acq, params):
        stitch_params = StitchParams.get(self.sess, **params)
        query = self.sess.query(Stitch).filter_by(acquisition_id=acq.id_, params_id=stitch_params.id_)
        return query.one()

    def stitch_get_or_create(self, acquisition, params):
        stitch_params = StitchParams.get_or_create(self.sess, **params)
        stitch = self.sess.query(Stitch).filter_by(acquisition=acquisition, params=stitch_params).one_or_none()
        if stitch:
            return stitch
        return Stitch.create(self.sess, acquisition=acquisition, params=stitch_params)

    def stitch_create(self, acquisition, params):
        stitch_params = StitchParams.get_or_create(self.sess, **params)
        return Stitch.create(self.sess, acquisition=acquisition, params=stitch_params)

    def stitch_round_get_or_create(self, stitch, rnd):
        for stitch_round in stitch.rounds:
            if stitch_round.rnd == rnd:
                return stitch_round
        return self.stitch_round_create(stitch, rnd)

    def stitch_round_create(self, stitch, rnd):
        for acq_round in stitch.acquisition.rounds:
            if acq_round.rnd == rnd:
                return StitchRound.create(self.sess, stitch=stitch, acquisition_round=acq_round, rnd=rnd)
        raise ThinPipelineError('Cannot create stitch_round until acquisition_round has been created')

    def stitch_round_run(self, stitch_round, overwrite=False):
        rnd_prefix = stitch_round.acquisition_round.prefix
        rnd = stitch_round.rnd
        processed_dir = stitch_round.path
        params = stitch_round.stitch.params.params
        return stitch_lib.stitch_round(rnd_prefix, rnd, processed_dir, overwrite=overwrite, **params)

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
