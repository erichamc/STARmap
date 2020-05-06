"""Database schema for thin pipline metadata."""
import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.ext.declarative import declared_attr, declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType
import stringcase


class TableMixin:
    """Common attributes and columns for all tables in schema."""
    @declared_attr
    def __tablename__(cls):  # pylint: disable=no-self-argument
        return stringcase.snakecase(cls.__name__)  # pylint: disable=no-member

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)


Base = declarative_base(cls=TableMixin)


class Environment(Base):
    """Key-value parameters specific to the workflow environment."""
    parameter = Column(String(32), unique=True)
    value = Column(String(256))


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(4096))
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', backref='acquisition')


class AcquisitionRound(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'))
    rnd = Column('round', Integer)
    type_ = Column('type', String(64))
    prefix = Column(String(256))

    channels = relationship('AcquisitionChannel', order_by='AcquisitionChannel.channel', backref='acquisition_round')


class AcquisitionChannel(Base):
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'))
    channel = Column(Integer)
    type_ = Column('type', String(64))
    wavelength_nm = Column(Integer)
    encoding = Column(String(256))


class StitchParams(Base):
    algorithm = Column(String(32))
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
    path = Column(String(4096))

    rounds = relationship('StitchRound', order_by='StitchRound.rnd', backref='stitch')
    acquisition = relationship('Acquisition', backref='stitches')
    params = relationship('StitchParams', backref='stitches')


class StitchRound(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'))
    rnd = Column('round', Integer)


class PreprocessParams(Base):
    """Parameters for preprocessing stage."""
    psf = Column(String(128))
    tophat_selem = Column(JSONType)
    psf_depth_multiplier = Column(Float)
    deconv_iters = Column(Integer)
    chunk_xy = Column(Integer)


class Preprocess(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'))
    params_id = Column(Integer, ForeignKey('preprocess_params.id'))
    path = Column(String(4096))

    rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', backref='preprocess')
    stitch = relationship('Stitch', backref='preprocesses')
    params = relationship('PreprocessParams', backref='preprocesses')


class PreprocessRound(Base):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'))
    rnd = Column('round', Integer)


class RegisterParams(Base):
    round_base = Column(Integer, nullable=False)
    channel_base = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)


class Register(Base):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)
    path = Column(String(4096))

    preprocess = relationship('Preprocess', backref='registers')
    params = relationship('RegisterParams', backref='registers')
