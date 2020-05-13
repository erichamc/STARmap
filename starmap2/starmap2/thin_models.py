"""Database schema for thin pipline."""

from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap2 import common_models

Base = common_models.Base
Metadata = Base.metadata  # pylint: disable=no-member
ParamsMixin = common_models.ParamsMixin
ProcessedMixin = common_models.ProcessedMixin


class PreprocessParams(Base, ParamsMixin):
    """Parameters for preprocessing stage."""
    psf = Column(String(128))
    tophat_selem = Column(JSONType)
    psf_depth_multiplier_x10 = Column(Integer)
    deconv_iters = Column(Integer)
    chunk_xy = Column(Integer)


class Preprocess(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('preprocess_params.id'), nullable=False)

    rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', backref='preprocess')
    stitch = relationship('Stitch', backref='preprocesses')
    params = relationship('PreprocessParams', backref='preprocesses')

    __table_args__ = (UniqueConstraint('stitch_id', 'params_id'), )


class PreprocessRound(Base, ProcessedMixin):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    __table_args__ = (UniqueConstraint('preprocess_id', 'round'), )


class RegisterParams(Base, ParamsMixin):
    round_base = Column(Integer, nullable=False)
    channel_base = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'channel_base', 'depth_xy'), )


class Register(Base, ProcessedMixin):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)

    preprocess = relationship('Preprocess', backref='registers')
    params = relationship('RegisterParams', backref='registers')

    __table_args__ = (UniqueConstraint('preprocess_id', 'params_id'), )


class NormalizeParams(Base, ParamsMixin):
    channel_base = Column(Integer, unique=True)


class Normalize(Base, ProcessedMixin):
    register_id = Column(Integer, ForeignKey('register.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('normalize_params.id'), nullable=False)

    register = relationship('Register', backref='normalizes')
    params = relationship('NormalizeParams', backref='normalizes')

    __table_args__ = (UniqueConstraint('register_id', 'params_id'), )


class FeaturizeParams(Base, ParamsMixin):
    round_base = Column(Integer, nullable=False)
    crop_shape = Column(JSONType, nullable=False)


class Featurize(Base, ProcessedMixin):
    normalize_id = Column(Integer, ForeignKey('normalize.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('featurize_params.id'), nullable=False)

    normalize = relationship('Normalize', backref='featurizes')
    params = relationship('FeaturizeParams', backref='featurizes')
