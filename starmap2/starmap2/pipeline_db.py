import os

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy_utils import create_database, database_exists, drop_database

DB_URL = os.environ['STARMAP_DB_URL']


def create_db(metadata, db_url=DB_URL, drop=False):
    if drop and database_exists(db_url):
        drop_database(db_url)
    create_database(db_url)
    db_engine = create_engine(db_url)
    metadata.create_all(db_engine)
    return


def create_session(db_url=DB_URL):
    engine = create_engine(db_url)
    maker = scoped_session(sessionmaker(bind=engine))
    return maker()
