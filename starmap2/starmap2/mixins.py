import os

from sqlalchemy import Column, DateTime, Integer, String, func
from sqlalchemy.ext.declarative import declared_attr
import stringcase

from starmap2 import io
from starmap2 import pipeline_utils

PROCESSED_PATH_VAR = 'STARMAP_PROCESSED_DATA_PATH'
VIZ_PATH_VAR = 'STARMAP_VIZ_DATA_PATH'


def get_processed_path():
    try:
        return os.environ[PROCESSED_PATH_VAR]
    except KeyError:
        raise KeyError('Need to set %s enviornmental variable' % PROCESSED_PATH_VAR)


def get_viz_path():
    try:
        return os.environ[VIZ_PATH_VAR]
    except KeyError:
        raise KeyError('Need to set %s enviornmental variable' % VIZ_PATH_VAR)


def processed_path_prefix(ctx):
    # If testing with sqlite at an absoluted, need to strip the leading slash. Otherwise,
    # the path join will drop the DATA_PATH.
    database = ctx.connection.engine.url.database.lstrip('/')
    return io.join(get_processed_path(), database)


def viz_path_prefix(ctx):
    # If testing with sqlite at an absoluted, need to strip the leading slash. Otherwise,
    # the path join will drop the DATA_PATH.
    database = ctx.connection.engine.url.database.lstrip('/')
    return io.join(get_viz_path(), database)


class BaseMixin:
    @declared_attr
    def __tablename__(cls):  # pylint: disable=no-self-argument
        return stringcase.snakecase(cls.__name__)  # pylint: disable=no-member

    key = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    def as_dict(self):
        return pipeline_utils.to_dict(self)


class ProcessedMixin:
    _path_prefix = Column(String(2048), default=processed_path_prefix)

    @property
    def path(self):
        if self.key is None:
            raise ValueError('Cannot get path of uncommitted metadata object')
        return io.join(self._path_prefix, self.__tablename__, f'{self.key:06d}')

    def as_dict(self):
        dct = super().as_dict()
        dct['path'] = self.path
        return dct


class VizMixin:
    _path_prefix = Column(String(2048), default=viz_path_prefix)

    @property
    def path(self):
        if self.key is None:
            raise ValueError('Cannot get path of uncommitted metadata object')
        return io.join(self._path_prefix, self.__tablename__, f'{self.key:06d}')

    def as_dict(self):
        dct = super().as_dict()
        dct['path'] = self.path
        return dct


class ParamsMixin:
    name = Column(String(256), unique=True)

    @classmethod
    def _param_cols(cls):
        return [col for col in cls.__table__.columns if col.name not in ('key', 'name', 'created_at', 'updated_at')]

    def as_dict(self):
        dct = {}
        for col in self._param_cols():
            value = getattr(self, col.name)
            if value is not None:
                dct[col.name] = getattr(self, col.name)
        return dct
