"""Metadata interface for thin section pipeline."""
import logging

from starmap2 import common_metadata
from starmap2 import pipeline_db
from starmap2 import registration_lib
from starmap2 import storage
from starmap2.thick_models import Metadata
from starmap2.thick_models import Register
from starmap2.thick_models import RegisterParams

logger = logging.getLogger(__name__)


class ThickPipelineError(Exception):
    pass


class ThinPipeline(common_metadata.CommonMetadata):
    @classmethod
    def from_env(cls, create_db=False, drop_db=False):
        if create_db:
            pipeline_db.create_db(Metadata, drop=drop_db)
        sess = pipeline_db.create_session()
        return cls(sess)

    def register_get(self, id_):
        return self.sess.query(Register).get(id_)

    def register_create(self, stitch, params):
        a_rounds = [r.rnd for r in stitch.acquisition.rounds]
        s_rounds = [r.rnd for r in stitch.rounds]
        if a_rounds != s_rounds:
            raise ThickPipelineError('Cannot register until all rounds are stitched:\naquired:   %s\nstitched: %s' %
                                     (a_rounds, s_rounds))
        params = RegisterParams.get_or_create(self.sess, **params)
        return Register.create(self.sess, stitch=stitch, params=params)

    def register_run(self, register, overwrite=False):
        metadata_rounds = register.stitch.acquisition.rounds
        round_groups = {str(rnd): [rnd] for rnd in len(metadata_rounds)}
        data_stitch = storage.read_stitch(register.stitch.path, round_groups)

        def find_dapi(md_round):
            for md_channel in md_round.channels:
                if md_channel.type_ == 'stain' and md_channel.encoding.lower() == 'dapi':
                    return md_channel.channel
            raise ThickPipelineError('No DAPI found to register round %s (%s)' % (md_round.rnd, md_round.prefix))

        dapi_channel = [find_dapi(md_round) for md_round in metadata_rounds]

        round_base = register.params.round_base
        upsample_factor = register.params.upsample_factor
        depth_xy = register.params.depth_xy

        data_base = data_stitch[round_base].sel(channel=dapi_channel[round_base])

        result = {}
        for rnd, data in data_stitch.items():
            if rnd == round_base:
                result[rnd] = data
            else:
                result[rnd] = registration_lib.register(data_base,
                                                        data,
                                                        dapi_channel[round_base],
                                                        depth_xy,
                                                        upsample_factor=upsample_factor)
        storage.write(result, register.path, overwrite=overwrite)
