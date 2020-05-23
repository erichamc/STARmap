"""Database schema for thin pipline."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.ext.declarative import as_declarative
from sqlalchemy.orm import relationship
from sqlalchemy_utils import JSONType

from starmap2 import pipeline_utils
from starmap2.mixins import BaseMixin, ParamsMixin, ProcessedMixin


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
    acquisition_id = Column(Integer, ForeignKey('acquisition.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)
    prefix = Column(String(256))
    kind = Column(String(64), nullable=False)

    channels = relationship('AcquisitionChannel',
                            order_by='AcquisitionChannel.channel',
                            cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('acquisition_id', 'round'), UniqueConstraint('acquisition_id', 'prefix'))


class AcquisitionChannel(Base):
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'), nullable=False)
    channel = Column(Integer, nullable=False)
    kind = Column(String(64))
    wavelength_nm = Column(Integer)
    encoding = Column(String(256))

    __table_args__ = (UniqueConstraint('acquisition_round_id', 'channel'), )


class StitchParams(ParamsMixin, Base):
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

    acquisition = relationship('Acquisition')
    rounds = relationship('StitchRound', order_by='StitchRound.rnd', cascade='all,delete,delete-orphan')
    params = relationship('StitchParams')
    preprocesses = relationship('Preprocess')

    __table_args__ = (UniqueConstraint('acquisition_id', 'params_id'), )

    def as_dict(self):
        dct = pipeline_utils.to_dict(self)
        dct['params'] = self.params.as_dict()
        dct['rounds'] = [r.as_dict() for r in self.rounds]
        # dct['vizes'] = [v.as_dict() for v in self.vizes]
        return dct


class StitchRound(ProcessedMixin, Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    acquisition_round_id = Column(Integer, ForeignKey('acquisition_round.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    stitch = relationship('Stitch')
    acquisition_round = relationship('AcquisitionRound')

    __table_args__ = (UniqueConstraint('stitch_id', 'round'), )


class PreprocessParams(ParamsMixin, Base):
    """Parameters for preprocessing stage."""
    psf = Column(String(128))
    tophat_selem = Column(JSONType)
    psf_depth_multiplier_x10 = Column(Integer)
    deconv_iters = Column(Integer)
    chunk_xy = Column(Integer)


class Preprocess(Base):
    stitch_id = Column(Integer, ForeignKey('stitch.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('preprocess_params.id'), nullable=False)

    rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', cascade='all,delete,delete-orphan')
    stitch = relationship('Stitch')
    params = relationship('PreprocessParams')
    registers = relationship('Register', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('stitch_id', 'params_id'), )


class PreprocessRound(ProcessedMixin, Base):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    rnd = Column('round', Integer, nullable=False)

    preprocess = relationship('Preprocess')

    __table_args__ = (UniqueConstraint('preprocess_id', 'round'), )


class RegisterParams(ParamsMixin, Base):
    round_base = Column(Integer, nullable=False)
    channel_base = Column(Integer, nullable=False)
    depth_xy = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint('round_base', 'channel_base', 'depth_xy'), )


class Register(ProcessedMixin, Base):
    preprocess_id = Column(Integer, ForeignKey('preprocess.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('register_params.id'), nullable=False)

    preprocess = relationship('Preprocess')
    params = relationship('RegisterParams')
    normalizes = relationship('Normalize', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('preprocess_id', 'params_id'), )


class NormalizeParams(ParamsMixin, Base):
    channel_base = Column(Integer, unique=True)


class Normalize(ProcessedMixin, Base):
    register_id = Column(Integer, ForeignKey('register.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('normalize_params.id'), nullable=False)

    register = relationship('Register')
    params = relationship('NormalizeParams')
    featurizes = relationship('Featurize', cascade='all,delete,delete-orphan')

    __table_args__ = (UniqueConstraint('register_id', 'params_id'), )


class FeaturizeParams(ParamsMixin, Base):
    round_base = Column(Integer, nullable=False)
    crop_shape = Column(JSONType, nullable=False)

    # Cannot make this constraint, as crop_shape is BLOB/TEXT with no key length.
    #__table_args__ = (UniqueConstraint('round_base', 'crop_shape'), )


class Featurize(ProcessedMixin, Base):
    normalize_id = Column(Integer, ForeignKey('normalize.id'), nullable=False)
    params_id = Column(Integer, ForeignKey('featurize_params.id'), nullable=False)

    normalize = relationship('Normalize')
    params = relationship('FeaturizeParams')

    __table_args__ = (UniqueConstraint('normalize_id', 'params_id'), )
