"""Database schema for thick pipline."""

from sqlalchemy import Column, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import relationship

from starmap2 import common_models

Base = common_models.Base
Metadata = Base.metadata  # pylint: disable=no-member
ParamsMixin = common_models.ParamsMixin
ProcessedMixin = common_models.ProcessedMixin


class RegisterParams(Base, ParamsMixin):
    round_base = Column(Integer, nullable=False)
    upsample_factor = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'upsample_factor', 'depth_xy'), )


class Register(Base, ProcessedMixin):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)

    stitch = relationship('Stitch', backref='registers')
    params = relationship('RegisterParams', backref='registers')

    __table_args__ = (UniqueConstraint('stitch_id', 'params_id'), )
