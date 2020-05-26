"""Metadata interface for thin section pipeline."""
import functools
import json
import logging

from starmap2 import barcode, io, raw_data, stitch_lib
from starmap2 import pipeline_utils as putils
from starmap2.thin_models import *  # pylint: disable=wildcard-import, unused-wildcard-import

logger = logging.getLogger(__name__)


class ThinPipelineError(Exception):
    pass


def recreate_db(db_name, instance_url=None):
    return putils.recreate_db(Metadata, db_name, instance_url)


def acquisition_create(name, dirname):
    raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
    fname_schema = raw_data_path.fname_schema()
    raw_schema = json.load(io.fopen(fname_schema, 'r'))
    schema = barcode.normalize_schema(raw_schema)

    acq = Acquisition(name=name, path=dirname, barcode_map=schema.get('barcode_map'))

    for rnd, round_info in enumerate(schema['rounds']):
        acq_round = AcquisitionRound(rnd=rnd, kind=round_info['kind'])

        for channel, channel_info in enumerate(round_info['channels']):
            acq_channel = AcquisitionChannel(channel=channel,
                                             kind=channel_info['kind'],
                                             wavelength_nm=channel_info.get('wavelength_nm'),
                                             encoding=channel_info.get('encoding'))
            acq_round.channels.append(acq_channel)
        acq.rounds.append(acq_round)
    return acq


class ThinPipeline:
    def __init__(self, db_name=None, db_engine=None):
        if db_name is None and db_engine is None:
            raise ThinPipelineError('Must specify one of db_name and db_engine')
        if db_name is not None and db_engine is not None:
            raise ThinPipelineError('Cannot specify both db_name and db_engine')

        if db_engine:
            self.db_engine = db_engine
        else:
            db_url = putils._db_url(db_name)
            self.db_engine = putils.create_engine(db_url)

    def acquisition_create(self, name, path):
        with putils.session_scope(self.db_engine) as sess:
            acq = acquisition_create(name, path)
            sess.add(acq)
            sess.commit()
            return acq.key

    def acquisition_round_prefix_add(self, acquisition_key, rnd, prefix):
        with putils.session_scope(self.db_engine) as sess:
            acquisition = sess.query(Acquisition).get(acquisition_key)
            acq_round = acquisition.get_round(rnd)
            if acq_round.prefix is not None:
                raise ThinPipelineError('Cannot overwrite existing prefix: %s' % acq_round.prefix)
            acq_round.prefix = io.join(acquisition.path, prefix)

    def stitch_round_create(self, stitch_key, rnd):
        with putils.session_scope(self.db_engine) as sess:
            stitch = sess.query(Stitch).get(stitch_key)
            stitch_round = stitch.create_round(rnd)
            sess.add(stitch_round)
            sess.commit()
            return stitch_round.key

    def preprocess_round_create(self, preprocess_key, rnd):
        with putils.session_scope(self.db_engine) as sess:
            preprocess = sess.query(Preprocess).get(preprocess_key)
            preprocess_round = preprocess.create_round(rnd)
            sess.add(preprocess_round)
            sess.commit()
            return preprocess_round.key

    # def register_create(self, preprocess, **params):
    #     a_rounds = [r.rnd for r in preprocess.stitch.acquisition.rounds]
    #     p_rounds = [r.rnd for r in preprocess.rounds]
    #     if a_rounds != p_rounds:
    #         raise ThinPipelineError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
    #                                 (a_rounds, p_rounds))
    #     params = RegisterParams.get_or_create(self.sess, **params)
    #     return Register.create(self.sess, preprocess=preprocess, params=params)


def add_methods():
    classes = [(Stitch, StitchParams), (Preprocess, PreprocessParams), (Register, RegisterParams),
               (Normalize, NormalizeParams), (Featurize, FeaturizeParams)]
    for clz, clz_params in classes:
        tname = clz.__tablename__
        setattr(ThinPipeline, '%s_create' % tname, functools.partialmethod(putils._create_processed, clz, clz_params))
        setattr(ThinPipeline, '%s_get' % tname, functools.partialmethod(putils._get_processed, clz))
        setattr(ThinPipeline, '%s_list' % tname, functools.partialmethod(putils._list, clz))
        setattr(ThinPipeline, '%s_delete' % tname, functools.partialmethod(putils._delete_processed, clz))

        tname_params = clz_params.__tablename__
        setattr(ThinPipeline, '%s_create' % tname_params, functools.partialmethod(putils._create_params, clz_params))
        setattr(ThinPipeline, '%s_get' % tname_params, functools.partialmethod(putils._get_params, clz_params))
        setattr(ThinPipeline, '%s_list' % tname_params, functools.partialmethod(putils._list, clz_params))
        setattr(ThinPipeline, '%s_delete' % tname_params, functools.partialmethod(putils._delete_params, clz_params))


add_methods()


def stitch_round_run(stitch_round, overwrite=False):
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
