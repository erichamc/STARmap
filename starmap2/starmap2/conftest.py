"""Common pytest fixtures for tests."""
import uuid

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker


@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    np.random.seed(42)


def pytest_addoption(parser):
    parser.addoption('--db_user', action='store')
    parser.addoption('--db_password', action='store')


@pytest.fixture(name='db_url', scope='module')
def fixture_db_url(request):
    db_user = request.config.getoption('--db_user')
    db_password = request.config.getoption('--db_password')
    rnd_str = uuid.uuid4().hex[:16]
    db_name = 'test_' + rnd_str
    return f'mysql+pymysql://{db_user}:{db_password}@localhost/{db_name}'


@pytest.fixture(name='db_engine', scope='module')
def fixture_db_engine(db_url):
    """Yields a SQLAlchemy engine which is disposed after the test session"""
    engine = create_engine(db_url)
    yield engine
    engine.dispose()


@pytest.fixture(name='db_session_factory', scope='module')
def fixture_db_session_factory(db_engine):
    """Returns a SQLAlchemy scoped session factory"""
    return scoped_session(sessionmaker(bind=db_engine))


@pytest.fixture(name='db_session', scope='module')
def fixture_db_session(db_session_factory):
    """Yields a SQLAlchemy connection which is rollbacked after the test"""
    session = db_session_factory()

    yield session

    session.rollback()
    session.close()
