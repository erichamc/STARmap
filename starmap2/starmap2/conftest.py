"""Common pytest fixtures for tests."""

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker


@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    np.random.seed(42)


def pytest_addoption(parser):
    parser.addoption('--db_url', action='store')


@pytest.fixture(name='db_url', scope='session')
def fixture_db_url(request):
    return request.config.getoption("--db_url")


@pytest.fixture(name='db_engine', scope='session')
def fixture_db_engine(db_url):
    """Tields a SQLAlchemy engine which is suppressed after the test session"""
    engine = create_engine(db_url)

    yield engine

    engine.dispose()


@pytest.fixture(name='db_session_factory', scope='session')
def fixture_db_session_factory(db_engine):
    """Returns a SQLAlchemy scoped session factory"""
    return scoped_session(sessionmaker(bind=db_engine))


@pytest.fixture(name='db_session', scope='function')
def fixture_db_session(db_session_factory):
    """Yields a SQLAlchemy connection which is rollbacked after the test"""
    session = db_session_factory()

    yield session

    session.rollback()
    session.close()
