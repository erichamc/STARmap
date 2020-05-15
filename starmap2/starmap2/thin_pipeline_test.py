"""Tests for pipeline_thin.py"""

import os
import pytest
from sqlalchemy_utils import database_exists, create_database, drop_database
from starmap2 import thin_pipeline
from starmap2 import thin_models

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(scope='module', autouse=True)
def fixture_test_db(db_engine):
    """Creates a test database for each test case."""
    assert not database_exists(db_engine.url), 'Test database already exists.'
    try:
        create_database(db_engine.url)
        thin_models.Metadata.create_all(db_engine)
        yield
    finally:
        drop_database(db_engine.url)


@pytest.fixture(name='mdata')
def fixture_mdata(db_session_factory):
    """Provides a metadata helper for each test case."""
    return thin_pipeline.ThinMetadata(db_session_factory)


def test_pipeline(mdata):
    prefixes = [
        '2020-02-14_20.33.39_20200214ofcthinretro',
        '2020-02-15_03.09.43_20200214ofcthinretro',
        '2020-02-15_09.45.13_20200214ofcthinretro',
        '2020-02-15_16.20.45_20200214ofcthinretro',
        '2020-02-15_22.55.56_20200214ofcthinretro',
        '2020-02-16_05.31.15_20200214ofcthinretro',
        '2020-02-16_12.07.04_20200214ofcthinretro',
        '2020-02-16_19.01.42_20200214ofcthinretro',
    ]

    with mdata:
        acq = mdata.acquisition_create('20200214ofcthinretro', '/media/ssd/data/raw/20200214ofcthinretro')
        for rnd, prefix in enumerate(prefixes):
            mdata.acquisition_round_add_prefix(acq, rnd, prefix)

        stitch = mdata.stitch_create(acq, params={'algorithm': 'single_fov', 'fov': 100})
        for rnd in range(len(acq.rounds)):
            mdata.stitch_round_create(stitch, rnd)

        preprocess = mdata.preprocess_create(stitch, params={'psf': 'fiji'})
        for rnd, prefix in enumerate(prefixes):
            mdata.preprocess_round_create(preprocess, rnd)

        register = mdata.register_create(preprocess, params={'round_base': 0, 'channel_base': 0, 'depth_xy': 512})
        normalize = mdata.normalize_create(register, params={'channel_base': 0})
        mdata.featurize_create(normalize, params={'round_base': 0, 'crop_shape': (3, 5, 5)})
