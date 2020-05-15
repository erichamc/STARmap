"""Database schema for thick pipline."""

import collections
import os

import stringcase
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.ext.declarative import as_declarative, declared_attr
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from sqlalchemy_utils import JSONType, ScalarListType

from starmap2 import io

DATA_PATH_VAR = 'STARMAP_PROCESSED_DATA_PATH'
try:
    DATA_PATH = os.environ[DATA_PATH_VAR]
except KeyError:
    raise KeyError('Need to set %s enviornmental variable' % DATA_PATH_VAR)


class ModelError(Exception):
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


class ProcessedMixin:
    _path_prefix = Column(String(2048), default=lambda ctx: io.join(DATA_PATH, ctx.connection.engine.url.database))

    @property
    def path(self):
        if self.id_ is None:
            raise ValueError('Cannot get path of uncommitted metadata object')
        return io.join(self._path_prefix, self.__tablename__, f'{self.id_:05d}')


class ParamsMixin:
    @classmethod
    def _query(cls, sess, **kwargs):
        query = sess.query(cls)
        for col in cls._param_cols():
            value = kwargs.get(col.name)
            if value is None:
                query = query.filter(col.is_(value))
            else:
                query = query.filter(col == value)
        return query

    @classmethod
    def get(cls, sess, **kwargs):
        return cls._query(sess, **kwargs).one()

    @classmethod
    def get_or_create(cls, sess, **kwargs):
        obj = cls._query(sess, **kwargs).one_or_none()
        return obj or cls.create(sess, **kwargs)

    @classmethod
    def _param_cols(cls):
        return [col for col in cls.__table__.columns if col.name not in ('id', 'created_at', 'updated_at')]

    @property
    def params(self):
        dct = {}
        for col in self._param_cols():
            val = getattr(self, col.name)
            if val is not None:
                dct[col.name] = val
        return dct


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(2048), nullable=False)
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', backref='acquisition')

    def get_round(self, rnd):
        for acq_round in self.rounds:  # Probably can do this as a query
            if acq_round.rnd == rnd:
                return acq_round
        raise ModelError(f'Did not find round in acquisition "{self.name}": {rnd}')

    def channel_map(self, type_, encoding, require_all=False):
        def get_channel(acq_round):
            channel = None
            for acq_channel in acq_round.channels:
                if acq_channel.type_ == type_ and acq_channel.encoding == encoding:
                    if channel is not None:
                        raise ModelError('Found duplicate (%s, %s) in round: %s' % (type_, encoding, acq_round.round))
                    channel = acq_channel.channel
            if channel is None and require_all:
                raise ModelError('Did not find (%s, %s) in round: %s' % (type_, encoding, acq_round.rnd))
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


class ScalarOrListFloatX100(TypeDecorator):
    """SqlAlchemy column type which stores a float or a fixed size list of floats to 0.01 precision."""
    impl = ScalarListType(int)

    def __init__(self, size, *args, **kwargs):
        super(ScalarOrListFloatX100, self).__init__(*args, **kwargs)
        self.size = size

    def process_bind_param(self, value, dialect):
        if value is not None:
            if isinstance(value, collections.Sequence):
                if len(value) != self.size:
                    raise ValueError('Expected sequence of size %d, got sequence: %s' % (self.size, value))
                value = [int(v * 100) for v in value]
            else:
                value = [int(value * 100)]
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            if len(value) == 1:
                value = value[0] / 100
            else:
                value = [v / 100 for v in value]
        return value


class DepthType(TypeDecorator):
    """SqlAlchemy column type which stores scalar or dict from x, y, and/or z to scalarr."""
    impl = ScalarListType(int)

    def process_bind_param(self, value, dialect):
        if value is not None:
            if isinstance(value, dict):
                for dim in value:
                    if dim not in ('z', 'y', 'x'):
                        raise ValueError('Bad depth dim: %s' % dim)
                value = [value.get(dim, 0) for dim in ('z', 'y', 'x')]
            else:
                value = [value]
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            if len(value) == 1:
                value = value[0]
            else:
                value = {dim: dim_val for dim, dim_val in zip(('z', 'y', 'x'), value) if dim_val != 0}
        return value


class DetectParams(Base, ParamsMixin):
    filter_size = Column(ScalarOrListFloatX100(3))
    gaussian_sigma = Column(ScalarOrListFloatX100(3))
    clip_sigma = Column(ScalarOrListFloatX100(2), nullable=False)
    hysteresis_sigma = Column(ScalarOrListFloatX100(2), nullable=False)
    fill_volume = Column(Integer)
    depth = Column(DepthType)


class Detect(Base, ProcessedMixin):
    register_id = Column(Integer, ForeignKey('register.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('detect_params.id'), nullable=False)

    register = relationship('Register', backref='detects')
    params = relationship('DetectParams', backref='detects')

    __table_args__ = (UniqueConstraint('register_id', 'params_id'), )
