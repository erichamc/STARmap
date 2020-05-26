"""Tests for thick_pipeline_test.py"""

import os

import pytest
from scipy import ndimage
from sqlalchemy_utils import create_database, database_exists, drop_database

from starmap2 import thick_models, thick_pipeline

TESTDATA = os.path.join(os.path.dirname(__file__), 'testdata')


@pytest.fixture(autouse=True)
def fixture_test_db(db_engine):
    """Creates a test database for each test case."""
    assert not database_exists(db_engine.url), 'Test database already exists.'
    try:
        create_database(db_engine.url)
        thick_models.Metadata.create_all(db_engine)
        yield
    finally:
        drop_database(db_engine.url)


@pytest.fixture(name='pline')
def fixture_pline(db_engine):
    """Provides a metadata helper for each test case."""
    return thick_pipeline.ThickPipeline(db_engine=db_engine)


@pytest.mark.db
def test_metadata(pline):
    prefixes = ['round_0', 'round_1']

    pline.stitch_params_create('fov_100', algorithm='single_fov', fov=100)
    pline.stitch_viz_params_create('downsamples=1', downsamples=1)
    pline.register_params_create('r0-DAPI-up1', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=512)
    pline.nucleus_detect_params_create('detect_baseline',
                                       round_base=0,
                                       stain_base=0,
                                       filter_size=1,
                                       gaussian_sigma=None,
                                       clip_sigma=(4, 4),
                                       hysteresis_sigma=(1, 3),
                                       fill_volume=216)
    pline.nucleus_segment_params_create('nuc_seg_baseline',
                                        maxima_method='region_max',
                                        maxima_footprint=7,
                                        watershed_connectivity=5)
    pline.cell_body_segment_params_create('cb_seg_baseline',
                                          footprint=ndimage.generate_binary_structure(3, 1),
                                          iterations=2)
    pline.analyze_params_create('none')

    acq_key = pline.acquisition_create('20191104OFC5s1', os.path.join(TESTDATA, 'pipeline_thick/raw/20191104OFC5s1'))
    for rnd, prefix in enumerate(prefixes):
        pline.acquisition_round_prefix_add(acq_key, rnd, prefix)

    stitch_key = pline.stitch_create(acq_key, 'fov_100')
    for rnd in range(len(prefixes)):
        unused_stitch_round_key = pline.stitch_round_create(stitch_key, rnd)

    stitch_viz_key = pline.stitch_viz_create(stitch_key, 'downsamples=1')
    for rnd in range(len(prefixes)):
        unused_stitch_viz_round_key = pline.stitch_viz_round_create(stitch_viz_key, rnd)

    register_key = pline.register_create(stitch_key, 'r0-DAPI-up1')
    nucleus_detect_key = pline.nucleus_detect_create(register_key, 'detect_baseline')
    nucleus_segment_key = pline.nucleus_segment_create(nucleus_detect_key, 'nuc_seg_baseline')
    cell_body_segment_key = pline.cell_body_segment_create(nucleus_segment_key, 'cb_seg_baseline')
    unused_analyze_key = pline.analyze_create(cell_body_segment_key, 'none')
