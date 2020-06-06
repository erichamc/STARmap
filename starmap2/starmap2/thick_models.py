"""Database schema for thick pipline."""
# pylint: disable=missing-class-docstring
# pylint: disable=missing-function-docstring

from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.ext.declarative import as_declarative
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap2 import pipeline_utils
from starmap2.pipeline_utils import ScalarOrListFloatX100, NumpyArrayType, ScalarOrTupleInt
from starmap2.mixins import BaseMixin, ParamsMixin, ProcessedMixin, VizMixin


class ModelError(Exception):
    pass


@as_declarative()
class Base(BaseMixin):
    """Common attributes, columns, and methods for all tables in schema."""


Metadata = Base.metadata  # pylint: disable=no-member


class Acquisition(Base):
    name = Column(String(256), unique=True)
    path = Column(String(2048), nullable=False)
    barcode_map = Column(JSONType)

    rounds = relationship('AcquisitionRound', order_by='AcquisitionRound.rnd', cascade='all,delete,delete-orphan')
    stitches = relationship('Stitch', cascade='all,delete,delete-orphan')

    def get_round(self, rnd):
        for acq_round in self.rounds:  # Probably can do this as a query
            if acq_round.rnd == rnd:
                return acq_round
        raise ModelError(f'Did not find round in acquisition "{self.name}": {rnd}')

    def channel_map(self, kind, encoding, require_all=False):
        def get_channel(acq_round):
            channel = None
            for acq_channel in acq_round.channels:
                if acq_channel.kind == kind and acq_channel.encoding == encoding:
                    if channel is not None:
                        raise ModelError('Found duplicate (%s, %s) in round: %s' % (kind, encoding, acq_round.round))
                    channel = acq_channel.channel
            if channel is None and require_all:
                raise ModelError('Did not find (%s, %s) in round: %s' % (kind, encoding, acq_round.rnd))
            return channel

        return {acq_round.rnd: get_channel(acq_round) for acq_round in self.rounds}

    def as_dict(self):
        dct = pipeline_utils.to_dict(self, skip_fields=['barcode_map'])
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        dct['stitches'] = [r.as_dict() for r in self.stitches]
        return dct


class AcquisitionRound(Base):
    parent_key = Column(Integer, ForeignKey('acquisition.key'), nullable=False)
    rnd = Column('round', Integer, nullable=False)
    prefix = Column(String(256))
    kind = Column(String(64), nullable=False)

    channels = relationship('AcquisitionChannel',
                            order_by='AcquisitionChannel.channel',
                            cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'round'), UniqueConstraint('parent_key', 'prefix'))

    def as_dict(self):
        dct = super().as_dict()
        dct['channels'] = [c.as_dict() for c in self.channels]
        return dct


class AcquisitionChannel(Base):
    parent_key = Column(Integer, ForeignKey('acquisition_round.key'), nullable=False)
    channel = Column(Integer, nullable=False)
    kind = Column(String(64))
    wavelength_nm = Column(Integer)
    encoding = Column(String(256))

    __table_args__ = (UniqueConstraint('parent_key', 'channel'), )


class StitchParams(ParamsMixin, Base):
    algorithm = Column(String(32), nullable=False)
    fov = Column(Integer)  # algorithm='single_fov'
    layout = Column(JSONType)  # algorithm='adjacent'
    stitch_channel = Column(JSONType)  # algorithm='terastitcher'
    tiff_shape = Column(JSONType)  # algorithm='terastitcher'
    num_threads = Column(Integer)  # algorithm='terastitcher'
    worker_tmp = Column(String(256))  # algorithm='terastitcher'
    trim_x = Column(ScalarOrTupleInt(2))  # algorithm='adjacent'
    trim_y = Column(ScalarOrTupleInt(2))  # algorithm='adjacent'
    trim_z = Column(ScalarOrTupleInt(2))  # algorithm='adjacent'
    trim_channel = Column(ScalarOrTupleInt(2))  # algorithm='adjacent'
    use_gpu = Column(Boolean)  # algorithm='terastitch'


class Stitch(Base):
    parent_key = Column(Integer, ForeignKey('acquisition.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('stitch_params.key'), nullable=False)

    acquisition = relationship('Acquisition')
    rounds = relationship('StitchRound', order_by='StitchRound.rnd', cascade='all,delete,delete-orphan')
    params = relationship('StitchParams')
    vizes = relationship('StitchViz', cascade='all,delete,delete-orphan')
    registers = relationship('Register', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

    def create_round(self, rnd):
        for acq_round in self.acquisition.rounds:
            if acq_round.rnd == rnd:
                return StitchRound(stitch=self, acquisition_round=acq_round, rnd=rnd)
        raise ModelError('Cannot create stitch_round until acquisition_round has been created')

    def as_dict(self):
        dct = super().as_dict()
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        dct['vizes'] = [v.as_dict() for v in self.vizes]
        return dct


class StitchRound(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
    acquisition_round_key = Column(Integer, ForeignKey('acquisition_round.key'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    stitch = relationship('Stitch')
    acquisition_round = relationship('AcquisitionRound')

    __table_args__ = (UniqueConstraint('parent_key', 'round'), )


class StitchVizParams(ParamsMixin, Base):
    downsamples = Column(Integer, unique=True)


class StitchViz(Base):
    parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('stitch_viz_params.key'), nullable=False)

    stitch = relationship('Stitch')
    params = relationship('StitchVizParams')
    rounds = relationship('StitchVizRound', order_by='StitchVizRound.rnd', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

    def create_round(self, rnd):
        for stitch_round in self.stitch.rounds:
            if stitch_round.rnd == rnd:
                return StitchVizRound(stitch_viz=self, stitch_round=stitch_round, rnd=rnd)
        raise ModelError('Cannot create stitch_viz_round until stitch_round has been created')

    def as_dict(self):
        dct = super().as_dict()
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        return dct


class StitchVizRound(VizMixin, Base):
    parent_key = Column(Integer, ForeignKey('stitch_viz.key'), nullable=False)
    rnd = Column('round', Integer, nullable=False)
    stitch_round_key = Column(Integer, ForeignKey('stitch_round.key'), nullable=False)

    stitch_viz = relationship('StitchViz')
    stitch_round = relationship('StitchRound')

    __table_args__ = (
        UniqueConstraint('parent_key', 'round'),
        UniqueConstraint('parent_key', 'stitch_round_key'),
    )


class RegisterParams(ParamsMixin, Base):
    round_base = Column(Integer, nullable=False)
    stain_base = Column(String(256), nullable=False)
    upsample_factor = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'stain_base', 'upsample_factor', 'depth_xy'), )


class Register(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('register_params.key'), nullable=False)

    stitch = relationship('Stitch')
    params = relationship('RegisterParams')
    nucleus_detects = relationship('NucleusDetect', cascade='all,delete,delete-orphan')

    viz = relationship('RegisterViz', uselist=False)

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class RegisterViz(VizMixin, Base):
    parent_key = Column(Integer, ForeignKey('register.key'), nullable=False, unique=True)
    parent = relationship('Register')


class NucleusDetectParams(ParamsMixin, Base):
    # TODO: Remove round_base and stain_base to a separate "extraction" stage.
    round_base = Column(Integer, nullable=False)
    stain_base = Column(String(256), nullable=False)
    filter_size = Column(ScalarOrTupleInt(3))
    gaussian_sigma = Column(ScalarOrListFloatX100(3))
    clip_sigma = Column(ScalarOrListFloatX100(2))
    hysteresis_sigma = Column(ScalarOrListFloatX100(2))
    fill_volume = Column(Integer)
    depth = Column(ScalarOrTupleInt(3))


class NucleusDetect(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('register.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('nucleus_detect_params.key'), nullable=False)

    register = relationship('Register')
    params = relationship('NucleusDetectParams')
    nucleus_segments = relationship('NucleusSegment', cascade='all,delete,delete-orphan')

    viz = relationship('NucleusDetectViz', uselist=False)

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class NucleusDetectViz(VizMixin, Base):
    parent_key = Column(Integer, ForeignKey('nucleus_detect.key'), nullable=False, unique=True)
    parent = relationship('NucleusDetect')


class NucleusSegmentParams(ParamsMixin, Base):
    maxima_method = Column(String(256), nullable=False)
    maxima_footprint = Column(JSONType, nullable=False)
    watershed_connectivity = Column(JSONType, nullable=False)
    watershed_metric = Column(String(64), default='data')


class NucleusSegment(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('nucleus_detect.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('nucleus_segment_params.key'), nullable=False)

    nucleus_detect = relationship('NucleusDetect')
    params = relationship('NucleusSegmentParams')
    cell_body_segments = relationship('CellBodySegment', cascade='all,delete,delete-orphan')

    viz = relationship('NucleusSegmentViz', uselist=False)

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class NucleusSegmentViz(VizMixin, Base):
    parent_key = Column(Integer, ForeignKey('nucleus_segment.key'), nullable=False, unique=True)
    parent = relationship('NucleusSegment')


class CellBodySegmentParams(ParamsMixin, Base):
    footprint = Column(NumpyArrayType)
    iterations = Column(Integer)


class CellBodySegment(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('nucleus_segment.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('cell_body_segment_params.key'), nullable=False)

    nucleus_segment = relationship('NucleusSegment')
    params = relationship('CellBodySegmentParams')
    analyses = relationship('Analyze', cascade='all,delete,delete-orphan')

    viz = relationship('CellBodySegmentViz', uselist=False)

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class CellBodySegmentViz(VizMixin, Base):
    parent_key = Column(Integer, ForeignKey('cell_body_segment.key'), nullable=False, unique=True)
    parent = relationship('CellBodySegment')


class AnalyzeParams(ParamsMixin, Base):
    pass


class Analyze(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('cell_body_segment.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('analyze_params.key'), nullable=False)

    cell_body_segment = relationship('CellBodySegment')
    params = relationship('AnalyzeParams')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )
