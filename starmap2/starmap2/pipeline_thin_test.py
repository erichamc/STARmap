"""Tests for pipeline_thin.py"""

import os
import pytest
from sqlalchemy_utils import database_exists, create_database, drop_database
from starmap2 import pipeline_thin
from starmap2 import pipeline_thin_models as models

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(scope='module', autouse=True)
def fixture_test_db(db_engine):
    """Creates a test database for each test case."""
    try:
        assert not database_exists(db_engine.url), 'Test database already exists.'
        create_database(db_engine.url)
        models.Base.metadata.create_all(db_engine)
        yield
    finally:
        drop_database(db_engine.url)


@pytest.fixture(name='thin')
def fixture_thin(db_session):
    """Provides a pipeline helper for each test case."""
    return pipeline_thin.PipelineThin(db_session)


def test_environment(thin, db_session):
    thin.set_environment('testdata/pipeline_thin/data', 'testdata/pipeline_thin/data')
    assert db_session.query(models.Environment).count() == 2


def test_acquisition(thin, db_session):
    name = '20200214ofcthinretro'
    path = os.path.join(TESTDATA, 'pipeline_thin/raw/20200214ofcthinretro')

    thin.add_acquisition(name, path)

    assert db_session.query(models.Acquisition).count() == 1
    assert db_session.query(models.AcquisitionRound).count() == 8
    assert db_session.query(models.AcquisitionChannel).count() == 34

    thin.add_acquisition_round_prefix(name, 3, 'test_prefix')

    assert db_session.query(models.AcquisitionRound).count() == 8

    query = db_session.query(models.AcquisitionRound).filter_by(round_=3)
    query = query.filter(models.AcquisitionRound.acquisition.has(name=name))
    acq_round = query.one()
    assert acq_round.prefix == 'test_prefix'
