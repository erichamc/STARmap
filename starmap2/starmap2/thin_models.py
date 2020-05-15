"""Database schema for thin pipline."""
import stringcase

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func, UniqueConstraint
from sqlalchemy.ext.declarative import as_declarative, declared_attr
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap2.mixins import ParamsMixin, ProcessedMixin


class ThinModelError(Exception):
    pass


@as_declarative()
class Base:
    """Common attributes, columns, and methods for all tables in schema."""
    @declared_attr
    def __tablename__(cls):  # pylint: disable=no-self-argument
        return stringcase.snakecase(cls.__name__)  # pylint: disable=no-member

    @classmethod
    def create(cls, sess, **kwargs):
        obj = cls(**kwargs)
        sess.add(obj)
        sess.commit()
        return obj

    @classmethod
    def get_by_id(cls, sess, id_):
        return sess.query(cls).get(id_)

    id_ = Column('id', Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


Metadata = Base.metadata  # pylint: disable=no-member


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(2048), nullable=False)
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', backref='acquisition')

    def get_round(self, rnd):
        for acq_round in self.rounds:  # Probably can do this as a query
            if acq_round.rnd == rnd:
                return acq_round
        raise ThinModelError(f'Did not find round in acquisition "{self.name}": {rnd}')

    def channel_map(self, type_, encoding, require_all=False):
        def get_channel(acq_round):
            channel = None
            for acq_channel in acq_round.channels:
                if acq_channel.type_ == type_ and acq_channel.encoding == encoding:
                    if channel is not None:
                        raise ThinModelError('Found duplicate (%s, %s) in round: %s' %
                                             (type_, encoding, acq_round.round))
                    channel = acq_channel.channel
            if channel is None and require_all:
                raise ThinModelError('Did not find (%s, %s) in round: %s' % (type_, encoding, acq_round.rnd))
            return channel

        return {acq_round.rnd: get_channel(acq_round) for acq_round in self.rounds}


class AcquisitionRound(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)
    prefix = Column(String(256))
    type_ = Column('type', String(64), nullable=False)

    channels = relationship('AcquisitionChannel', order_by='AcquisitionChannel.channel', backref='acquisition_round')

    __table_args__ = (UniqueConstraint('acquisition_id', 'round'), UniqueConstraint('acquisition_id', 'prefix'))


class AcquisitionChannel(Base):
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'), nullable=False)
    channel = Column(Integer, nullable=False)
    type_ = Column('type', String(64))
    wavelength_nm = Column(Integer)
    encoding = Column(String(256))

    __table_args__ = (UniqueConstraint('acquisition_round_id', 'channel'), )


class StitchParams(Base, ParamsMixin):
    algorithm = Column(String(32), nullable=False)
    fov = Column(Integer)
    layout = Column(JSONType)
    stitch_channels_dct = Column(JSONType)
    tiff_shape = Column(JSONType)
    num_threads = Column(Integer)
    force_remote = Column(Boolean)
    worker_tmp = Column(String(1024))
    debug = Column(Boolean)


class Stitch(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('stitch_params.id'), nullable=False)

    rounds = relationship('StitchRound', order_by='StitchRound.rnd', backref='stitch')
    acquisition = relationship('Acquisition', backref='stitches')
    params = relationship('StitchParams', backref='stitches')

    __table_args__ = (UniqueConstraint('acquisition_id', 'params_id'), )


class StitchRound(Base, ProcessedMixin):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    acquisition_round = relationship('AcquisitionRound')

    __table_args__ = (UniqueConstraint('stitch_id', 'round'), )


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
