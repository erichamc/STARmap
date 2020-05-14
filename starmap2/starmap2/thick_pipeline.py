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


class ThickPipeline(common_metadata.CommonMetadata):
    @classmethod
    def from_env(cls, db_name, create_db=False, drop_db=False):
        if create_db:
            pipeline_db.create_db(Metadata, db_name, drop=drop_db)
        sess = pipeline_db.create_session(db_name)
        return cls(sess)

    def register_get(self, id_):
        return self.sess.query(Register).get(id_)

    def register_get_or_create(self, stitch, params):
        register_params = RegisterParams.get_or_create(self.sess, **params)
        register = self.sess.query(Register).filter_by(stitch=stitch, params=register_params).one_or_none()
        if register:
            return register
        a_rounds = [r.rnd for r in stitch.acquisition.rounds]
        s_rounds = [r.rnd for r in stitch.rounds]
        if a_rounds != s_rounds:
            raise ThickPipelineError('Cannot register until all rounds are stitched:\naquired:   %s\nstitched: %s' %
                                     (a_rounds, s_rounds))
        return Register.create(self.sess, stitch=stitch, params=register_params)

    def register_run(self, register, overwrite=False):
        stitch_paths = {}
        for rnd, stitch_round in enumerate(register.stitch.rounds):
            stitch_paths[rnd] = [stitch_round.path]

        data_stitch = storage.read_stitch(stitch_paths)

        channels = register.stitch.acquisition.channel_map('stain', 'DAPI', require_all=True)

        round_base = register.params.round_base
        upsample_factor = register.params.upsample_factor
        depth_xy = register.params.depth_xy

        base = data_stitch[round_base].sel(round=round_base, channel=channels[round_base])
        print(base)

        result = {}
        for rnd, data in data_stitch.items():
            if rnd == round_base:
                result[rnd] = data
            else:
                result[rnd] = registration_lib.register(base,
                                                        data,
                                                        channels[rnd],
                                                        depth_xy,
                                                        upsample_factor=upsample_factor)
        storage.write(result, register.path, overwrite=overwrite)
