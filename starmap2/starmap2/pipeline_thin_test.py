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


def test_pipeline(thin, db_session):
    sess = db_session

    # Verify environment
    processed_data_dir = 'testdata/pipeline_thin/data'
    thin.set_env('processed_data_dir', processed_data_dir)

    assert sess.query(models.Environment).count() == 1

    # Verify acquisition
    name = '20200214ofcthinretro'
    path = os.path.join(TESTDATA, 'pipeline_thin/raw/20200214ofcthinretro')
    thin.create_acquisition(name, path)

    assert sess.query(models.Acquisition).count() == 1
    assert sess.query(models.AcquisitionRound).count() == 8
    assert sess.query(models.AcquisitionChannel).count() == 34

    # Verify acquisition round
    thin.create_acquisition_round_prefix(name, 3, 'test_prefix')

    query = sess.query(models.AcquisitionRound).filter_by(rnd=3)
    query = query.filter(models.AcquisitionRound.acquisition.has(name=name))
    acq_round = query.one()

    assert acq_round.prefix == 'test_prefix'

    # Verify stitch
    thin.create_stitch(name, {'algorithm': 'single_fov', 'fov': 100})

    stitch = sess.query(models.Stitch).one()
    assert stitch.path == os.path.join(processed_data_dir, 'stitch', '1')

    # Verify stitch round
    thin.create_stitch_round(stitch, rnd=0)

    # Verify preprocess
    preprocess = thin.create_preprocess(stitch, {'psf': 'fiji'})

    # Verify preprocess round
    thin.create_preprocess_round(preprocess, rnd=1)

    # Verify register
    thin.create_register(preprocess, {'round_base': 0, 'channel_base': 1, 'depth_xy': 32})
