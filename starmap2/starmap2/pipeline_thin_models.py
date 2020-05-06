import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.ext.declarative import declared_attr, declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType
import stringcase


class CommonBase:
    @declared_attr
    def __tablename__(cls):
        return stringcase.snakecase(cls.__name__)

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)


Base = declarative_base(cls=CommonBase)


class Environment(Base):
    """Table with parameters specific to the workflow environment."""
    parameter = Column(String(32), unique=True)
    value = Column(String(256))


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(4096))
    barcode_map = Column(JSONType)


class AcquisitionRound(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'))
    round_ = Column('round', Integer)
    type_ = Column('type', String(64))
    prefix = Column(String(256), nullable=True)

    acquisition = relationship('Acquisition', backref='rounds')


class AcquisitionChannel(Base):
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'))
    channel = Column(Integer)
    type_ = Column('type', String(64))
    wavelength_nm = Column(Integer, nullable=True)
    encoding = Column(String(256), nullable=True)

    acquisition_round = relationship('AcquisitionRound', backref='channels')


class StitchParams(Base):
    algorithm = Column(String(32), nullable=True)
    fov = Column(Integer, nullable=True)
    layout = Column(JSONType, nullable=True)
    stitch_channels_dct = Column(JSONType, nullable=True)
    tiff_shape = Column(JSONType, nullable=True)
    num_threads = Column(Integer, nullable=True)
    force_remote = Column(Boolean, nullable=True)
    worker_tmp = Column(String(1024), nullable=True)
    debug = Column(Boolean, nullable=True)


class Stitch(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'))
    stitch_params_id = Column(Integer, ForeignKey('stitch_params.id'))
    path = Column(String(4096))

    acquisition = relationship('Acquisition', backref='stitches')
    stitch_params = relationship('StitchParams', backref='stitch_params_list')


class StitchRound(Base):
    stitched_id = Column(Integer, ForeignKey('stitch.id'))
    round_ = Column('round', Integer)
    group = Column(String(256))

    stitch = relationship('Stitch', backref='rounds')


# @SCHEMA
# class PreprocessParams(dj.Manual):
#     definition = """
#     preprocess_params_id: int auto_increment
#     ---
#     psf: varchar(32)
#     tophat_selem: blob
#     psf_depth_multiplier: float
#     dconv_iters: int
#     chunk_xy: int

#     preprocess_params_ts = CURRENT_TIMESTAMP : timestamp
#     """

# @SCHEMA
# class Preprocessed(dj.Manual):
#     definition = """
#     -> Stitched
#     -> PreprocessParams
#     ---
#     preprocessed_path: varchar(4096)
#     preprocessed_ts = CURRENT_TIMESTAMP : timestamp
#     """

#     class Round(dj.Part):
#         definition = """
#         -> Preprocessed
#         round: int
#         ---
#         preprocessed_group: varchar(64)
#         proprocessed_ts = CURRENT_TIMESTAMP : timestamp
#         """

# @SCHEMA
# class RegisterParams(dj.Manual):
#     definition = """
#     register_params_id: int auto_increment
#     ---
#     round_base: int
#     channel_base: int
#     depth_xy: int
#     """

# @SCHEMA
# class Registered(dj.Manual):
#     definition = """
#     -> Preprocessed.proj(dummy_round='round')
#     -> RegisterParams
#     ---
#     registered_path: varchar(4096)
#     registered_ts = CURRENT_TIMESTAMP : timestamp
#     """
