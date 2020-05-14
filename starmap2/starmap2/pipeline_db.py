import os

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy_utils import create_database, database_exists, drop_database

DB_URL_VAR = 'STARMAP_DB_URL'
try:
    DB_URL = os.environ[DB_URL_VAR]
except KeyError:
    raise KeyError('Need to set %s enviornmental variable' % DB_URL_VAR)


def create_db(metadata, db_name, db_url=DB_URL, drop=False):
    full_db_url = f'{db_url}/{db_name}'
    print('url', full_db_url)
    if drop and database_exists(full_db_url):
        drop_database(full_db_url)
    create_database(full_db_url)
    db_engine = create_engine(full_db_url)
    metadata.create_all(db_engine)
    return


def create_session(db_name, db_url=DB_URL):
    full_db_url = f'{db_url}/{db_name}'
    engine = create_engine(full_db_url)
    maker = scoped_session(sessionmaker(bind=engine))
    return maker()
