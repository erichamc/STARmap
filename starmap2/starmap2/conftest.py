"""Common pytest fixtures for tests."""
import uuid

import numpy as np
import pytest
from sqlalchemy import create_engine

@pytest.fixture
def random():
    """Sets a deterministic seed for the random number generator."""
    np.random.seed(42)


def pytest_addoption(parser):
    parser.addoption('--db_instance_url', action='store', default='sqlite:////tmp')
    parser.addoption('--db_name', action='store')


@pytest.fixture(name='db_url')
def fixture_db_url(request):
    db_instance_url = request.config.getoption('--db_instance_url')
    db_name = request.config.getoption('--db_name')
    if not db_name:
        rnd_str = uuid.uuid4().hex[:16]
        db_name = 'test_' + rnd_str
    return f'{db_instance_url}/{db_name}'


@pytest.fixture(name='db_engine')
def fixture_db_engine(db_url):
    """Yields a SQLAlchemy engine which is disposed after the test session"""
    engine = create_engine(db_url)
    yield engine
    engine.dispose()


@pytest.fixture(name='db_session')
def fixture_db_session(db_engine):
    """Returns a SQLAlchemy scoped session factory"""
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
