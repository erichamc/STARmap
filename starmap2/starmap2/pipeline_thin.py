"""Metadata interface for thin section pipeline."""
import json

from starmap2 import barcode
from starmap2 import io
from starmap2.pipeline_thin_models import *  # pylint: disable=wildcard-import, unused-wildcard-import
from starmap2 import raw_data


class PipelineError(Exception):
    pass


class PipelineThin:
    def __init__(self, db_session):
        self.sess = db_session

    def set_env(self, parameter, value):
        env = Environment(parameter=parameter, value=value)
        self.sess.add(env)
        self.sess.commit()

    def get_env(self, parameter):
        env = self.sess.query(Environment).filter_by(parameter=parameter).one()
        return env.value

    def get_acquisition(self, name):
        return self.sess.query(Acquisition).filter_by(name=name).one()

    def create_acquisition(self, name, dirname):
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
        return acq

    def add_acquisition_round_prefix(self, acquisition, rnd, prefix):
        acq_round = acquisition.get_round(rnd)
        assert acq_round.prefix is None, 'Cannot overwrite existing prefix'
        acq_round.prefix = prefix
        self.sess.add(acq_round)
        self.sess.commit()
        return acq_round

    def create_stitch(self, acquisition, params):
        return Stitch.create(self.sess, acquisition=acquisition, params=StitchParams.get_or_create(**params))

    def create_stitch_round(self, stitch, rnd):
        return StitchRound.create(self.sess, stitch=stitch, rnd=rnd)

    def create_preprocess(self, stitch, params):
        return Preprocess.create(self.sess, stitch=stitch, params=Preprocess.get_or_create(**params))

    def create_preprocess_round(self, preprocess, rnd):
        return PreprocessRound.create(self.sess, preprocess=preprocess, rnd=rnd)

    def create_register(self, preprocess, params):
        a_rounds = [r.rnd for r in preprocess.stitch.acquisition.rounds]
        p_rounds = [r.rnd for r in preprocess.rounds]
        if a_rounds != p_rounds:
            raise PipelineError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
                                (a_rounds, p_rounds))
        return Register.create(preprocess=preprocess, params=RegisterParams.get_or_create(**params))
