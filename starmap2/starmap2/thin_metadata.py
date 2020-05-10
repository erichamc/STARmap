"""Metadata interface for thin section pipeline."""
import json
import logging

from starmap2 import barcode
from starmap2 import io
from starmap2 import pipeline_db
from starmap2.thin_models import *  # pylint: disable=wildcard-import, unused-wildcard-import
from starmap2 import raw_data

logger = logging.getLogger(__name__)


class ThinMetadataError(Exception):
    pass


class ThinMetadata:
    def __init__(self, sess):
        self.sess = sess

    @classmethod
    def from_env(cls, create_db=False, drop_db=False):
        if create_db:
            pipeline_db.create_db(Base.metadata, drop=drop_db)
        sess = pipeline_db.create_session()
        return ThinMetadata(sess)

    def acquisition_get(self, id_):
        return self.sess.query(Acquisition).get(id_)

    def acquisition_create(self, name, dirname):
        raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
        fname_schema = raw_data_path.fname_schema()
        raw_schema = json.load(io.fopen(fname_schema, 'r'))
        schema = barcode.normalize_schema(raw_schema)

        acq = Acquisition(name=name, path=dirname, barcode_map=schema['barcode_map'])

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
        acq_round.prefix = prefix
        self.sess.add(acq_round)
        self.sess.commit()
        logger.info('Created acquisition round "%s", %i with id=%i', acquisition.name, rnd, acq_round.id_)
        return acq_round

    def stitch_get(self, id_):
        return self.sess.query(Stitch).get(id_)

    def stitch_create(self, acquisition, params):
        return Stitch.create(self.sess, acquisition=acquisition, params=StitchParams.get_or_create(self.sess, **params))

    def stitch_round_create(self, stitch, rnd):
        return StitchRound.create(self.sess, stitch=stitch, rnd=rnd)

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
            raise ThinMetadataError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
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
