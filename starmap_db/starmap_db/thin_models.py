"""Database schema for thin pipline."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.ext.declarative import as_declarative
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap_db import pipeline_utils
from starmap_db.mixins import BaseMixin, ParamsMixin, ProcessedMixin
from starmap_db.pipeline_utils import ScalarOrTupleInt


class ThinModelError(Exception):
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
        raise ThinModelError(f'Did not find round in acquisition "{self.name}": {rnd}')

    def channel_map(self, kind, encoding, require_all=False):
        def get_channel(acq_round):
            channel = None
            for acq_channel in acq_round.channels:
                if acq_channel.kind == kind and acq_channel.encoding == encoding:
                    if channel is not None:
                        raise ThinModelError('Found duplicate (%s, %s) in round: %s' %
                                             (kind, encoding, acq_round.round))
                    channel = acq_channel.channel
            if channel is None and require_all:
                raise ThinModelError('Did not find (%s, %s) in round: %s' % (kind, encoding, acq_round.rnd))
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
    preprocesses = relationship('Preprocess')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

    def create_round(self, rnd):
        for acq_round in self.acquisition.rounds:
            if acq_round.rnd == rnd:
                return StitchRound(stitch=self, acquisition_round=acq_round, rnd=rnd)
        raise ThinModelError('Cannot create stitch_round until acquisition_round has been created')

    def as_dict(self):
        dct = super().as_dict()
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        return dct


class StitchRound(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
    acquisition_round_key = Column(Integer, ForeignKey('acquisition_round.key'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    stitch = relationship('Stitch')
    acquisition_round = relationship('AcquisitionRound')

    __table_args__ = (
        UniqueConstraint('parent_key', 'round'),
        UniqueConstraint('parent_key', 'acquisition_round_key'),
    )


class PreprocessParams(ParamsMixin, Base):
    """Parameters for preprocessing stage."""
    psf = Column(String(128))
    tophat_selem = Column(JSONType)
    psf_depth_multiplier_x10 = Column(Integer)
    deconv_iters = Column(Integer)
    chunk_xy = Column(Integer)


class Preprocess(Base):
    parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('preprocess_params.key'), nullable=False)

    rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', cascade='all,delete,delete-orphan')
    stitch = relationship('Stitch')
    params = relationship('PreprocessParams')
    registers = relationship('Register', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

    def create_round(self, rnd):
        for stitch_round in self.stitch.rounds:
            if stitch_round.rnd == rnd:
                return PreprocessRound(preprocess=self, stitch_round=stitch_round, rnd=rnd)
        raise ThinModelError('Cannot create preprocess_round until stitch_round has been created')

    def as_dict(self):
        dct = super().as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        dct['params'] = self.params.as_dict()
        return dct


class PreprocessRound(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('preprocess.key'), nullable=False)
    stitch_round_key = Column(Integer, ForeignKey('stitch_round.key'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    preprocess = relationship('Preprocess')
    stitch_round = relationship('StitchRound')

    __table_args__ = (
        UniqueConstraint('parent_key', 'round'),
        UniqueConstraint('parent_key', 'stitch_round_key'),
    )


class RegisterParams(ParamsMixin, Base):
    round_base = Column(Integer, nullable=False)
    channel_base = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'channel_base', 'depth_xy'), )


class Register(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('preprocess.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('register_params.key'), nullable=False)

    preprocess = relationship('Preprocess')
    params = relationship('RegisterParams')
    normalizes = relationship('Normalize', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class NormalizeParams(ParamsMixin, Base):
    channel_base = Column(Integer, unique=True)


class Normalize(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('register.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('normalize_params.key'), nullable=False)

    register = relationship('Register')
    params = relationship('NormalizeParams')
    featurizes = relationship('Featurize', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )


class FeaturizeParams(ParamsMixin, Base):
    round_base = Column(Integer, nullable=False)
    crop_shape = Column(JSONType, nullable=False)

    # Cannot make this constraint, as crop_shape is BLOB/TEXT with no key length.
    #__table_args__ = (UniqueConstraint('round_base', 'crop_shape'), )


class Featurize(ProcessedMixin, Base):
    parent_key = Column(Integer, ForeignKey('normalize.key'), nullable=False)
    params_key = Column(Integer, ForeignKey('featurize_params.key'), nullable=False)

    normalize = relationship('Normalize')
    params = relationship('FeaturizeParams')

    __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )
