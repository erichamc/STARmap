"""Metadata interface for thin section pipeline."""
import json

from starmap2 import barcode
from starmap2 import io
from starmap2 import pipeline_thin_models as models
from starmap2 import raw_data


class PipelineThin:
    def __init__(self, db_session):
        self.sess = db_session

    def set_environment(self, processed_data_dir, viz_data_dir):
        pdir = models.Environment(parameter='processed_data_dir', value=processed_data_dir)
        vdir = models.Environment(parameter='viz_data_dir', value=viz_data_dir)
        self.sess.add_all([pdir, vdir])
        self.sess.commit()
        return pdir, vdir

    def add_acquisition(self, aquisition_name, dirname):
        raw_data_path = raw_data.RawDataPath(dirname, round_names=None)
        fname_schema = raw_data_path.fname_schema()
        raw_schema = json.load(io.fopen(fname_schema, 'r'))
        schema = barcode.normalize_schema(raw_schema)

        acq = models.Acquisition(name=aquisition_name, path=dirname, barcode_map=schema['barcode_map'])

        for rnd, round_info in enumerate(schema['rounds']):
            acq_round = models.AcquisitionRound(round_=rnd, type_=round_info['type'])

            for channel, channel_info in enumerate(round_info['channels']):
                acq_channel = models.AcquisitionChannel(channel=channel,
                                                        type_=channel_info['type'],
                                                        wavelength_nm=channel_info.get('wavelength_nm'),
                                                        encoding=channel_info.get('encoding'))
                acq_round.channels.append(acq_channel)
            acq.rounds.append(acq_round)
        self.sess.add(acq)
        self.sess.commit()
        return acq

    def add_acquisition_round_prefix(self, acquisition_name, rnd, prefix):
        query = self.sess.query(models.AcquisitionRound).filter_by(round_=rnd)
        query = query.filter(models.AcquisitionRound.acquisition.has(name=acquisition_name))
        acq_round = query.one()

        assert acq_round.prefix is None

        acq_round.prefix = prefix
        self.sess.add(acq_round)
        self.sess.commit()

        return acq_round
