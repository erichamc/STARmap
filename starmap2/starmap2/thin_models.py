"""Database schema for thin pipline."""
import os
import uuid

import datajoint as dj
dj.config['enable_python_native_blobs'] = True

from starmap2 import io


class ThinModelsError(Exception):
    pass


def get_schema_from_env():
    prefix = os.environ['STARMAP_DB_PREFIX']
    processing_dir = os.environ['STARMAP_PROCESSED_DATA_PATH']
    viz_dir = os.environ['STARMAP_VIZ_DATA_PATH']
    return get_schema(prefix, processing_dir, viz_dir)


def get_schema(prefix, processing_dir, viz_dir):
    db_name = f'{prefix}_thin'
    schema = dj.schema(db_name)

    class ThinModels:
        @schema
        class Acquisition(dj.Manual):
            definition = """
            acquisition_name: varchar(256)
            ---
            acquisition_path: varchar(2048)
            acquisition_barcode_map = NULL: blob
            acquisition_ts = CURRENT_TIMESTAMP : timestamp
            """

            class AcquisitionRound(dj.Part):
                definition = """
                -> master
                acquisition_round: int
                ---
                acquisition_round_kind: varchar(256)
                """

            class AcquisitionChannel(dj.Part):
                definition = """
                -> Acquisition.AcquisitionRound
                acquisition_channel: int
                ---
                acquisition_channel_encoding: varchar(256)
                acquisition_channel_kind = NULL: varchar(256)
                acquisition_channel_wavelength_nm = NULL: int
                """

        @schema
        class AcquisitionRoundPrefix(dj.Manual):
            definition = """
            -> Acquisition.AcquisitionRound
            ---
            acquisition_round_prefix: varchar(2048)
            acquisition_round_prefix_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class StitchParams(dj.Manual):
            definition = """
            stitch_params_name: varchar(256)
            ---
            algorithm: varchar(256)
            fov = NULL: int
            layout = NULL: blob
            stitch_channel = NULL: blob
            tiff_shape = NULL: blob
            num_threads = NULL: int
            worker_tmp = NULL: varchar(2048)
            tiff_tmp = NULL: varchar(2048)
            trim_x = NULL: blob
            trim_y = NULL: blob
            trim_z = NULL: blob
            use_gpu = NULL: tinyint
            """

        @schema
        class Stitch(dj.Manual):
            definition = """
            -> Acquisition
            -> StitchParams
            ---
            stitch_ts = CURRENT_TIMESTAMP : timestamp
            """

        @schema
        class StitchRound(dj.Manual):
            definition = """
            -> Stitch
            stitch_round: int
            ---
            stitch_round_path: varchar(2048)

            stitch_round_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = processing_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'stitch_round_path': path})

        @schema
        class StitchRoundViz(dj.Manual):
            definition = """
            -> StitchRound
            ---
            stitch_round_viz_path: varchar(2048)
            stitch_round_viz_ts = CURRENT_TIMESTAMP : timestamp
            """
            _dir = viz_dir

            def make(self, key):
                uid = uuid.uuid4().hex
                path = io.join(self._dir, self.database, self.table_name, uid)
                self.insert1({**key, 'stitch_round_viz_path': path})

        @classmethod
        def add_acquisition(self, name, path, schema):
            self.Acquisition.insert1(
                dict(acquisition_name=name, acquisition_path=path, acquisition_barcode_map=schema.get('barcode_map')))

            for rnd, round_info in enumerate(schema['rounds']):
                self.Acquisition.AcquisitionRound.insert1(
                    dict(acquisition_name=name, acquisition_round=rnd, acquisition_round_kind=round_info['kind']))
                for channel, channel_info in enumerate(round_info['channels']):
                    self.Acquisition.AcquisitionChannel.insert1(
                        dict(acquisition_name=name,
                             acquisition_round=rnd,
                             acquisition_channel=channel,
                             acquisition_channel_kind=channel_info.get('kind'),
                             acquisition_channel_wavelength_nm=channel_info.get('wavelength_nm'),
                             acquisition_channel_encoding=channel_info.get('encoding')))

    return schema, ThinModels


# class PreprocessParams(ParamsMixin, Base):
#     """Parameters for preprocessing stage."""
#     psf = Column(String(128))
#     tophat_selem = Column(JSONType)
#     psf_depth_multiplier_x10 = Column(Integer)
#     deconv_iters = Column(Integer)
#     chunk_xy = Column(Integer)

# class Preprocess(Base):
#     parent_key = Column(Integer, ForeignKey('stitch.key'), nullable=False)
#     params_key = Column(Integer, ForeignKey('preprocess_params.key'), nullable=False)

#     rounds = relationship('PreprocessRound', order_by='PreprocessRound.rnd', cascade='all,delete,delete-orphan')
#     stitch = relationship('Stitch')
#     params = relationship('PreprocessParams')
#     registers = relationship('Register', cascade='all,delete,delete-orphan')

#     __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

#     def create_round(self, rnd):
#         for stitch_round in self.stitch.rounds:
#             if stitch_round.rnd == rnd:
#                 return PreprocessRound(preprocess=self, stitch_round=stitch_round, rnd=rnd)
#         raise ThinModelError('Cannot create preprocess_round until stitch_round has been created')

#     def as_dict(self):
#         dct = super().as_dict()
#         dct['rounds'] = [r.as_dict() for r in self.rounds]
#         dct['params'] = self.params.as_dict()
#         return dct

# class PreprocessRound(ProcessedMixin, Base):
#     parent_key = Column(Integer, ForeignKey('preprocess.key'), nullable=False)
#     stitch_round_key = Column(Integer, ForeignKey('stitch_round.key'), nullable=False)
#     rnd = Column('round', Integer, nullable=False)

#     preprocess = relationship('Preprocess')
#     stitch_round = relationship('StitchRound')

#     __table_args__ = (
#         UniqueConstraint('parent_key', 'round'),
#         UniqueConstraint('parent_key', 'stitch_round_key'),
#     )

# class RegisterParams(ParamsMixin, Base):
#     round_base = Column(Integer, nullable=False)
#     channel_base = Column(Integer, nullable=False)
#     depth_xy = Column(Integer, nullable=False)

#     __table_args__ = (UniqueConstraint('round_base', 'channel_base', 'depth_xy'), )

# class Register(ProcessedMixin, Base):
#     parent_key = Column(Integer, ForeignKey('preprocess.key'), nullable=False)
#     params_key = Column(Integer, ForeignKey('register_params.key'), nullable=False)

#     preprocess = relationship('Preprocess')
#     params = relationship('RegisterParams')
#     normalizes = relationship('Normalize', cascade='all,delete,delete-orphan')

#     __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

# class NormalizeParams(ParamsMixin, Base):
#     channel_base = Column(Integer, unique=True)

# class Normalize(ProcessedMixin, Base):
#     parent_key = Column(Integer, ForeignKey('register.key'), nullable=False)
#     params_key = Column(Integer, ForeignKey('normalize_params.key'), nullable=False)

#     register = relationship('Register')
#     params = relationship('NormalizeParams')
#     featurizes = relationship('Featurize', cascade='all,delete,delete-orphan')

#     __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )

# class FeaturizeParams(ParamsMixin, Base):
#     round_base = Column(Integer, nullable=False)
#     crop_shape = Column(JSONType, nullable=False)

#     # Cannot make this constraint, as crop_shape is BLOB/TEXT with no key length.
#     #__table_args__ = (UniqueConstraint('round_base', 'crop_shape'), )

# class Featurize(ProcessedMixin, Base):
#     parent_key = Column(Integer, ForeignKey('normalize.key'), nullable=False)
#     params_key = Column(Integer, ForeignKey('featurize_params.key'), nullable=False)

#     normalize = relationship('Normalize')
#     params = relationship('FeaturizeParams')

#     __table_args__ = (UniqueConstraint('parent_key', 'params_key'), )
