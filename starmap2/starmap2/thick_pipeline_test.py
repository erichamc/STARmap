"""Tests for pipeline_thin.py"""

import os

import pytest
from scipy import ndimage
from sqlalchemy_utils import create_database, database_exists, drop_database

from starmap2 import thick_models, thick_pipeline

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
def fixture_mdata(db_session):
    """Provides a metadata helper for each test case."""
    return thick_pipeline.ThickMetadata(db_session)


def test_pipeline(mdata):
    prefixes = ['round_0', 'round_1']

    acq = mdata.acquisition_create('20191104OFC5s1', os.path.join(TESTDATA, 'pipeline_thick/raw/20191104OFC5s1'))
    for rnd, prefix in enumerate(prefixes):
        mdata.acquisition_round_add_prefix(acq, rnd, prefix)

    stitch = mdata.stitch_create(acq, algorithm='single_fov', fov=100)
    for rnd in range(len(acq.rounds)):
        mdata.stitch_round_create(stitch, rnd)

    register = mdata.register_get_or_create(stitch, round_base=0, upsample_factor=1, depth_xy=512)

    nuclei_detect = mdata.nuclei_detect_get_or_create(register,
                                                      filter_size=1,
                                                      gaussian_sigma=None,
                                                      clip_sigma=(4, 4),
                                                      hysteresis_sigma=(1, 3),
                                                      fill_volume=216)

    nuclei_segment = mdata.nuclei_segment_get_or_create(nuclei_detect,
                                                        maxima_method='region_max',
                                                        maxima_footprint=7,
                                                        connectivity=5)

    cell_body_segment = mdata.cell_body_segment_get_or_create(nuclei_segment,
                                                              footprint=ndimage.generate_binary_structure(3, 1),
                                                              iterations=2)
