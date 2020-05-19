import os

from sqlalchemy import Column, String

from starmap2 import io

DATA_PATH_VAR = 'STARMAP_PROCESSED_DATA_PATH'
try:
    DATA_PATH = os.environ[DATA_PATH_VAR]
except KeyError:
    raise KeyError('Need to set %s enviornmental variable' % DATA_PATH_VAR)


def default_path_prefix(ctx):
    # If testing with sqlite at an absoluted, need to strip the leading slash. Otherwise,
    # the path join will drop the DATA_PATH.
    database = ctx.connection.engine.url.database.lstrip('/')
    return io.join(DATA_PATH, database)


class ProcessedMixin:
    _path_prefix = Column(String(2048), default=default_path_prefix)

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

    def as_dict(self):
        dct = {}
        for col in self._param_cols():
            value = getattr(self, col.name)
            if value is not None:
                dct[col.name] = getattr(self, col.name)
        return dct
