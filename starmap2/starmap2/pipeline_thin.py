"""Metadata interface for thin section pipeline."""
import json

from starmap2 import barcode
from starmap2 import io
from starmap2.pipeline_thin_models import *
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

    def create_acquisition(self, aquisition_name, dirname):
        raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
        fname_schema = raw_data_path.fname_schema()
        raw_schema = json.load(io.fopen(fname_schema, 'r'))
        schema = barcode.normalize_schema(raw_schema)

        acq = Acquisition(name=aquisition_name, path=dirname, barcode_map=schema['barcode_map'])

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

    def create_acquisition_round_prefix(self, acquisition_name, rnd, prefix):
        query = self.sess.query(AcquisitionRound)
        query = query.filter(AcquisitionRound.acquisition.has(name=acquisition_name))
        query = query.filter_by(rnd=rnd)
        acq_round = query.one()

        assert acq_round.prefix is None, 'Cannot overwrite existing prefix'

        acq_round.prefix = prefix
        self.sess.add(acq_round)
        self.sess.commit()

        return acq_round

    def create_stitch(self, acquisition_name, params_dct):
        acquisition = self.sess.query(Acquisition).filter_by(name=acquisition_name).one()
        params = StitchParams(**params_dct)
        stitch = Stitch(acquisition=acquisition, params=params)
        self.sess.add(stitch)
        self.sess.commit()

        processed_data_dir = self.get_env('processed_data_dir')
        stitch.path = io.join(processed_data_dir, 'stitch', str(stitch.id))
        self.sess.commit()

        return stitch

    def create_stitch_round(self, stitch, rnd):
        stitch_round = StitchRound(rnd=rnd)
        stitch_round.stitch = stitch
        self.sess.add(stitch_round)
        self.sess.commit()
        return stitch_round

    def create_preprocess(self, stitch, params_dct):
        params = PreprocessParams(**params_dct)
        preprocess = Preprocess(stitch=stitch, params=params)
        self.sess.add(preprocess)
        self.sess.commit()
        return preprocess

    def create_preprocess_round(self, preprocess, rnd):
        preprocess_round = PreprocessRound(rnd=rnd)
        preprocess_round.preprocess = preprocess
        self.sess.add(preprocess_round)
        self.sess.commit()
        return preprocess_round

    def create_register(self, preprocess, params_dct):
        a_rounds = [r.rnd for r in preprocess.stitch.acquisition.rounds]
        p_rounds = [r.rnd for r in preprocess.rounds]
        if a_rounds != p_rounds:
            raise PipelineError('Cannot register until all rounds are processed:\naquired:   %s\nprocessed: %s' %
                                (a_rounds, p_rounds))
        params = RegisterParams(**params_dct)
        register = Register(preprocess=preprocess, params=params)
        self.sess.add(register)
        self.sess.commit()
        return register
