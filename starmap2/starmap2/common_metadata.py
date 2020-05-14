"""Metadata interface for thin section pipeline."""
import json
import logging

from starmap2 import barcode
from starmap2 import io
from starmap2 import raw_data
from starmap2 import stitch_lib
from starmap2.common_models import Acquisition
from starmap2.common_models import AcquisitionChannel
from starmap2.common_models import AcquisitionRound
from starmap2.common_models import Stitch
from starmap2.common_models import StitchParams
from starmap2.common_models import StitchRound

logger = logging.getLogger(__name__)


class CommonMetadataError(Exception):
    pass


class CommonMetadata:
    def __init__(self, sess):
        self.sess = sess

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
        raise CommonMetadataError('Cannot create stitch_round until acquisition_round has been created')

    def stitch_round_run(self, stitch_round, overwrite=False):
        rnd_prefix = stitch_round.acquisition_round.prefix
        rnd = stitch_round.rnd
        processed_dir = stitch_round.path
        params = stitch_round.stitch.params.params
        return stitch_lib.stitch_round(rnd_prefix, rnd, processed_dir, overwrite=overwrite, **params)


def to_dict(obj, skip_fields):
    skip_fields = set(skip_fields)
    skip_fields.add('_sa_instance_state')
    return {field: obj.__dict__[field] for field in obj.__dict__ if field not in skip_fields}
