"""Database schema for thin pipline metadata."""
import os

import stringcase
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, create_engine, func
from sqlalchemy.ext.declarative import declarative_base, declared_attr
from sqlalchemy.orm import relationship, scoped_session, sessionmaker
from sqlalchemy_utils import JSONType, create_database, database_exists, drop_database

from starmap2 import io

DATA_PATH = os.environ['STARMAP_PROCESSED_DATA_PATH']


def create_db(db_url, drop=False):
    if drop and database_exists(db_url):
        drop_database(db_url)
    create_database(db_url)
    db_engine = create_engine(db_url)
    Base.metadata.create_all(db_engine)
    return session_from_engine(db_engine)


def session_from_url(db_url):
    engine = create_engine(db_url)
    return session_from_engine(engine)


def session_from_engine(engine):
    maker = scoped_session(sessionmaker(bind=engine))
    return maker()


class CommonBaseTable:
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

    id_ = Column('id', Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


Base = declarative_base(cls=CommonBaseTable)


class ProcessedMixin:
    _path_prefix = Column(String(2048), default=DATA_PATH)

    @property
    def path(self):
        if self.id_ is None:
            raise ValueError('Cannot get path of uncommitted metadata object')
        return io.join(self._path_prefix, self.__tablename__, f'{self.id_:05d}')


class ParamsMixin:
    @classmethod
    def get_or_create(cls, sess, **kwargs):
        query = sess.query(cls)
        for col in cls._param_cols():
            value = kwargs.get(col.name)
            if value is None:
                query = query.filter(col.is_(value))
            else:
                query = query.filter(col == value)
        obj = query.one_or_none()
        return obj or cls.create(sess, **kwargs)

    @classmethod
    def _param_cols(cls):
        return [col for col in cls.__table__.columns if col.name not in ('id', 'created_at', 'updated_at')]

    @property
    def params(self):
        return {col.name: getattr(self, col.name) for col in self._param_cols()}


class Environment(Base):
    """Key-value parameters specific to the workflow environment."""
    parameter = Column(String(32), unique=True)
    value = Column(String(256), nullable=False)


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(2048), nullable=False)
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', backref='acquisition')


class AcquisitionRound(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'))
    rnd = Column('round', Integer, nullable=False)
    prefix = Column(String(256))
    type_ = Column('type', String(64), nullable=False)

    channels = relationship('AcquisitionChannel', order_by='AcquisitionChannel.channel', backref='acquisition_round')


class AcquisitionChannel(Base):
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'))
    channel = Column(Integer, nullable=False)
    type_ = Column('type', String(64))
    wavelength_nm = Column(Integer)
    encoding = Column(String(256))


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
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'))
    params_id = Column(Integer, ForeignKey('stitch_params.id'))

    rounds = relationship('StitchRound', order_by='StitchRound.rnd', backref='stitch')
    acquisition = relationship('Acquisition', backref='stitches')
    params = relationship('StitchParams', backref='stitches')


class StitchRound(Base, ProcessedMixin):
    stitch_id = Column(Integer, ForeignKey('stitch.id'))
    rnd = Column('round', Integer)


class PreprocessParams(Base, ParamsMixin):
    """Parameters for preprocessing stage."""
    psf = Column(String(128))
    tophat_selem = Column(JSONType)
    psf_depth_multiplier = Column(Float)
    deconv_iters = Column(Integer)
    chunk_xy = Column(Integer)


class Preprocess(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'))
    params_id = Column(Integer, ForeignKey('preprocess_params.id'))

    rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', backref='preprocess')
    stitch = relationship('Stitch', backref='preprocesses')
    params = relationship('PreprocessParams', backref='preprocesses')


class PreprocessRound(Base, ProcessedMixin):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'))
    rnd = Column('round', Integer)


class RegisterParams(Base, ParamsMixin):
    round_base = Column(Integer, nullable=False)
    channel_base = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)


class Register(Base, ProcessedMixin):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)

    preprocess = relationship('Preprocess', backref='registers')
    params = relationship('RegisterParams', backref='registers')
