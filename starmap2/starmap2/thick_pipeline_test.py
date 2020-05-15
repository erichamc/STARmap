"""Tests for pipeline_thin.py"""

import os
import pytest
from sqlalchemy_utils import database_exists, create_database, drop_database
from starmap2 import thick_pipeline
from starmap2 import thick_models

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(scope='module', autouse=True)
def fixture_test_db(db_engine):
    """Creates a test database for each test case."""
    assert not database_exists(db_engine.url), 'Test database already exists.'
    try:
        create_database(db_engine.url)
        thick_models.Metadata.create_all(db_engine)
        yield
    finally:
        drop_database(db_engine.url)


@pytest.fixture(name='mdata')
def fixture_mdata(db_session_factory):
    """Provides a metadata helper for each test case."""
    return thick_pipeline.ThickMetadata(db_session_factory)


def test_pipeline(mdata):
    prefixes = ['round_0', 'round_1']

    with mdata:
        acq = mdata.acquisition_create('20191104OFC5s1', os.path.join(TESTDATA, 'pipeline_thick/raw/20191104OFC5s1'))
        for rnd, prefix in enumerate(prefixes):
            mdata.acquisition_round_add_prefix(acq, rnd, prefix)

        stitch = mdata.stitch_create(acq, params={'algorithm': 'single_fov', 'fov': 100})
        for rnd in range(len(acq.rounds)):
            mdata.stitch_round_create(stitch, rnd)

        mdata.register_get_or_create(stitch, params={'round_base': 0, 'upsample_factor': 1, 'depth_xy': 512})
