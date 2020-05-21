"""Database schema for thick pipline."""
# pylint: disable=missing-class-docstring
# pylint: disable=missing-function-docstring

import stringcase
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.ext.declarative import as_declarative, declared_attr
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap2 import pipeline_utils
from starmap2.pipeline_utils import ScalarOrListFloatX100, NumpyArrayType, ScalarOrTupleInt
from starmap2.mixins import ParamsMixin, ProcessedMixin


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

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    def as_dict(self):
        return pipeline_utils.to_dict(self)


Metadata = Base.metadata  # pylint: disable=no-member


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(2048), nullable=False)
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', backref='acquisition')
    stitches = relationship('Stitch')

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

    def as_dict(self):
        dct = pipeline_utils.to_dict(self, skip_fields=['barcode_map'])
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        dct['stitches'] = [r.as_dict() for r in self.stitches]
        return dct


class AcquisitionRound(Base):
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)
    prefix = Column(String(256))
    type_ = Column('type', String(64), nullable=False)

    channels = relationship('AcquisitionChannel', order_by='AcquisitionChannel.channel', backref='acquisition_round')

    __table_args__ = (UniqueConstraint('acquisition_id', 'round'), UniqueConstraint('acquisition_id', 'prefix'))

    def as_dict(self):
        dct = pipeline_utils.to_dict(self)
        dct['channels'] = [c.as_dict() for c in self.channels]
        return dct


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
    acquisition = relationship('Acquisition')
    params = relationship('StitchParams')
    vizes = relationship('StitchViz')

    __table_args__ = (UniqueConstraint('acquisition_id', 'params_id'), )

    def as_dict(self):
        dct = pipeline_utils.to_dict(self)
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        dct['vizes'] = [v.as_dict() for v in self.vizes]
        return dct


class StitchRound(Base, ProcessedMixin):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    acquisition_round = relationship('AcquisitionRound')

    __table_args__ = (UniqueConstraint('stitch_id', 'round'), )


class StitchVizParams(Base, ParamsMixin):
    downsamples = Column(Integer, unique=True)


class StitchViz(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('stitch_viz_params.id'), nullable=False)

    stitch = relationship('Stitch')
    params = relationship('StitchVizParams')
    rounds = relationship('StitchRoundViz', order_by='StitchRoundViz.rnd')

    __table_args__ = (UniqueConstraint('stitch_id', 'params_id'), )

    def as_dict(self):
        dct = pipeline_utils.to_dict(self)
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        return dct


class StitchRoundViz(Base, ProcessedMixin):
    stitch_viz_id = Column(Integer, ForeignKey('stitch_viz.id'), nullable=False)
    stitch_round_id = Column(Integer, ForeignKey('stitch_round.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    stitch_viz = relationship('StitchViz')
    stitch_round = relationship('StitchRound')

    __table_args__ = (UniqueConstraint('stitch_round_id', 'round'), )


class RegisterParams(Base, ParamsMixin):
    round_base = Column(Integer, nullable=False)
    stain_base = Column(String(256), nullable=False)
    upsample_factor = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'upsample_factor', 'depth_xy'), )


class Register(Base, ProcessedMixin):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)

    stitch = relationship('Stitch', backref='registers')
    params = relationship('RegisterParams', backref='registers')

    __table_args__ = (UniqueConstraint('stitch_id', 'params_id'), )


class NucleusDetectParams(Base, ParamsMixin):
    # TODO: Remove round_base and stain_base to a separate "extraction" stage.
    round_base = Column(Integer, nullable=False)
    stain_base = Column(String(256), nullable=False)
    filter_size = Column(ScalarOrTupleInt(3))
    gaussian_sigma = Column(ScalarOrListFloatX100(3))
    clip_sigma = Column(ScalarOrListFloatX100(2))
    hysteresis_sigma = Column(ScalarOrListFloatX100(2))
    fill_volume = Column(Integer)
    depth = Column(ScalarOrTupleInt(3))


class NucleusDetect(Base, ProcessedMixin):
    register_id = Column(Integer, ForeignKey('register.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('nucleus_detect_params.id'), nullable=False)

    register = relationship('Register', backref='nucleus_detects')
    params = relationship('NucleusDetectParams', backref='nucleus_detects')

    __table_args__ = (UniqueConstraint('register_id', 'params_id'), )


class NucleusSegmentParams(Base, ParamsMixin):
    maxima_method = Column(String(256), nullable=False)
    maxima_footprint = Column(JSONType, nullable=False)
    watershed_connectivity = Column(JSONType, nullable=False)


class NucleusSegment(Base, ProcessedMixin):
    nucleus_detect_id = Column(Integer, ForeignKey('nucleus_detect.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('nucleus_segment_params.id'), nullable=False)

    nucleus_detect = relationship('NucleusDetect', backref='nucleus_segments')
    params = relationship('NucleusSegmentParams', backref='nucleus_segments')

    __table_args__ = (UniqueConstraint('nucleus_detect_id', 'params_id'), )


class CellBodySegmentParams(Base, ParamsMixin):
    footprint = Column(NumpyArrayType)
    iterations = Column(Integer)


class CellBodySegment(Base, ProcessedMixin):
    nucleus_segment_id = Column(Integer, ForeignKey('nucleus_segment.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('cell_body_segment_params.id'), nullable=False)

    nucleus_segment = relationship('NucleusSegment', backref='cell_body_segments')
    params = relationship('CellBodySegmentParams', backref='cell_body_segments')

    __table_args__ = (UniqueConstraint('nucleus_segment_id', 'params_id'), )


class AnalyzeParams(Base, ParamsMixin):
    pass


class Analyze(Base, ProcessedMixin):
    cell_body_segment_id = Column(Integer, ForeignKey('cell_body_segment.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('analyze_params.id'), nullable=False)

    cell_body_segment = relationship('CellBodySegment', backref='analyses')
    params = relationship('AnalyzeParams', backref='analyses')

    __table_args__ = (UniqueConstraint('cell_body_segment_id', 'params_id'), )
