import collections
from contextlib import contextmanager
import os

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.orm.exc import NoResultFound
from sqlalchemy.types import TypeDecorator
from sqlalchemy_utils import JSONType, ScalarListType
from sqlalchemy_utils import create_database, database_exists, drop_database


class PipelineError(Exception):
    pass


def _db_url(db_name, instance_url=None):
    if instance_url is None:
        db_host = os.environ['STARMAP_DB_HOST']
        db_user = os.environ['STARMAP_DB_USER']
        db_pass = os.environ['STARMAP_DB_PASS']
        db_port = os.environ.get('STARMAP_DB_PORT', 3306)
        instance_url = f'{db_user}:{db_pass}@{db_host}:{db_port}'
    return f'mysql+pymysql://{instance_url}/{db_name}'


def recreate_db(metadata, db_name, instance_url=None):
    db_url = _db_url(db_name, instance_url)
    if database_exists(db_url):
        drop_database(db_url)
    create_database(db_url)
    db_engine = create_engine(db_url)
    metadata.create_all(db_engine)


class BaseApi:
    def __init__(self, db_engine, clz):
        self.clz = clz
        self.db_engine = db_engine

    def dump(self):
        with session_scope(self.db_engine) as sess:
            return [obj.as_dict() for obj in sess.query(self.clz).all()]


class SimpleApi(BaseApi):
    def get(self, key):
        with session_scope(self.db_engine) as sess:
            return sess.query(self.clz).get(key).as_dict()

    def create(self, **kwargs):
        with session_scope(self.db_engine) as sess:
            obj = self.clz(**kwargs)
            sess.add(obj)
            sess.commit()
            print('%s object created with key: %s' % (obj.__tablename__, obj.key))
            return obj.key

    def delete(self, key):
        with session_scope(self.db_engine) as sess:
            obj = sess.query(self.clz).get(key)
            sess.delete(obj)


class ParamsApi(BaseApi):
    def get(self, name):
        with session_scope(self.db_engine) as sess:
            return sess.query(self.clz).filter_by(name=name).one().as_dict()

    def create(self, name, **kwargs):
        with session_scope(self.db_engine) as sess:
            obj = self.clz(name=name, **kwargs)
            sess.add(obj)
            sess.commit()
            return obj.key

    def delete(self, name):
        with session_scope(self.db_engine) as sess:
            obj = sess.query(self.clz).filter_by(name=name).one()
            sess.delete(obj)


class ProcessedApi(SimpleApi):
    def __init__(self, db_engine, clz, clz_params):
        super().__init__(db_engine, clz)
        self.clz_params = clz_params

    def create(self, parent_key, name):
        with session_scope(self.db_engine) as sess:
            try:
                params = sess.query(self.clz_params).filter_by(name=name).one()
            except NoResultFound:
                raise PipelineError('Could not find %s with name %s' % (self.clz_params.__tablename__, name))
            obj = self.clz(parent_key=parent_key, params=params)
            sess.add(obj)
            sess.commit()
            print('%s object created with key: %s' % (obj.__tablename__, obj.key))
            return obj.key


class ProcessedRoundApi(ProcessedApi):
    def round_create(self, key, rnd):
        with session_scope(self.db_engine) as sess:
            obj = sess.query(self.clz).get(key)
            obj_round = obj.create_round(rnd)
            sess.add(obj_round)
            sess.commit()
            print('%s round object created with key: %s' % (obj_round.__tablename__, obj_round.key))
            return obj_round.key


@contextmanager
def session_scope(db_engine):
    session_maker = scoped_session(sessionmaker(bind=db_engine))
    session = session_maker()
    try:
        yield session
        session.commit()
    except:
        session.rollback()
        raise
    finally:
        session.close()


def to_dict(obj, skip_fields=None):
    if skip_fields is None:
        skip_fields = set()
    else:
        skip_fields = set(skip_fields)
    skip_fields.add('_sa_instance_state')
    return {field: obj.__dict__[field] for field in obj.__dict__ if field not in skip_fields}


class CommonMetadata:
    def __init__(self, sess):
        self.sess = sess

    @classmethod
    @contextmanager
    def scope(cls, db_name, instance_url=None):
        db_url = _db_url(db_name, instance_url)
        db_engine = create_engine(db_url)
        with session_scope(db_engine) as db_session:
            yield cls(db_session)


class ScalarOrListFloatX100(TypeDecorator):
    """SqlAlchemy column type which stores a float or a fixed size list of floats to 0.01 precision."""
    impl = ScalarListType(int)

    def __init__(self, size, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.size = size

    def process_bind_param(self, value, dialect):
        if value is not None:
            if isinstance(value, collections.Sequence):
                if len(value) != self.size:
                    raise ValueError('Expected sequence of size %d, got sequence: %s' % (self.size, value))
                value = [int(v * 100) for v in value]
            else:
                value = [int(value * 100)]
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            if len(value) == 1:
                value = value[0] / 100
            else:
                value = [v / 100 for v in value]
        return value


class ScalarOrTupleInt(TypeDecorator):
    """SqlAlchemy column type which stores a float or a fixed size list of floats to 0.01 precision."""
    impl = ScalarListType(int)

    def __init__(self, size, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.size = size

    def process_bind_param(self, value, dialect):
        if value is not None:
            if isinstance(value, collections.Sequence):
                if len(value) != self.size:
                    raise ValueError('Expected sequence of size %d, got sequence: %s' % (self.size, value))
            else:
                value = [int(value)]
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            if len(value) == 1:
                value = value[0]
            else:
                value = tuple(value)
        return value


class NumpyArrayType(TypeDecorator):
    """SqlAlchemy column type which stores numpy array as JSON."""
    impl = JSONType

    def process_bind_param(self, value, dialect):
        if value is not None:
            value = value.tolist()
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return np.array(value)
        return value
