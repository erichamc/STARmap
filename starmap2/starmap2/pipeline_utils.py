from contextlib import contextmanager
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy_utils import create_database, database_exists, drop_database


def _db_url(db_name, instance_url=None):
    if instance_url is None:
        instance_url = os.environ['STARMAP_DB_URL']
    return f'{instance_url}/{db_name}'


def recreate_db(metadata, db_name, instance_url=None):
    db_url = _db_url(db_name, instance_url)
    if database_exists(db_url):
        drop_database(db_url)
    create_database(db_url)
    db_engine = create_engine(db_url)
    metadata.create_all(db_engine)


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


def to_dict(obj, skip_fields):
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
