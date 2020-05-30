"""Tests for pipeline_thin.py"""

import os

import pytest
from sqlalchemy_utils import create_database, database_exists, drop_database

from starmap2 import thin_models, thin_pipeline

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(autouse=True)
def fixture_test_db(db_engine):
    """Creates a test database for each test case."""
    assert not database_exists(db_engine.url), 'Test database already exists.'
    try:
        create_database(db_engine.url)
        thin_models.Metadata.create_all(db_engine)
        yield
    finally:
        drop_database(db_engine.url)


@pytest.fixture(name='pline')
def fixture_mdata(db_engine):
    """Provides a metadata helper for each test case."""
    return thin_pipeline.ThinPipeline(db_engine=db_engine)


@pytest.mark.db
def test_pipeline(pline, tmp_path, monkeypatch):
    monkeypatch.setenv('STARMAP_PROCESSED_DATA_PATH', f'{tmp_path}/processed/')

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

    pline.stitch_params.create('fov_100', algorithm='single_fov', fov=100)
    pline.preprocess_params.create('fiji', psf='fiji')
    pline.register_params.create('baseline', round_base=0, channel_base=0, depth_xy=512)
    pline.normalize_params.create('chn0', channel_base=0)
    pline.featurize_params.create('rnd0_3-5-5', round_base=0, crop_shape=(3, 5, 5))

    acq_key = pline.acquisition.create('20200214ofcthinretro',
                                       os.path.join(TESTDATA, 'pipeline_thin/raw/20200214ofcthinretro'))
    for rnd, prefix in enumerate(prefixes):
        pline.acquisition.round_prefix_add(acq_key, rnd, prefix)

    stitch_key = pline.stitch.create(acq_key, 'fov_100')
    for rnd in range(len(prefixes)):
        unused_stitch_round_key = pline.stitch.round_create(stitch_key, rnd)

    preprocess_key = pline.preprocess.create(stitch_key, 'fiji')
    for rnd in range(len(prefixes)):
        pline.preprocess.round_create(preprocess_key, rnd)

    register_key = pline.register.create(preprocess_key, 'baseline')
    normalize_key = pline.normalize.create(register_key, 'chn0')
    unused_featurize_key = pline.featurize.create(normalize_key, 'rnd0_3-5-5')
