"""Tests for pipeline_thin.py"""

import os

import dask
import numpy as np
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


@pytest.fixture(name='mdata')
def fixture_mdata(db_session):
    """Provides a metadata helper for each test case."""
    return thick_pipeline.ThickMetadata(db_session)


@pytest.mark.db
def test_pipeline(mdata):
    prefixes = ['round_0', 'round_1']

    acq = mdata.acquisition_create('20191104OFC5s1', os.path.join(TESTDATA, 'pipeline_thick/raw/20191104OFC5s1'))
    for rnd, prefix in enumerate(prefixes):
        mdata.acquisition_round_add_prefix(acq, rnd, prefix)

    stitch = mdata.stitch_create(acq, algorithm='single_fov', fov=100)
    for rnd in range(len(acq.rounds)):
        mdata.stitch_round_create(stitch, rnd)

    register = mdata.register_get_or_create(stitch, round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=512)

    nucleus_detect = mdata.nucleus_detect_get_or_create(register,
                                                        round_base=0,
                                                        stain_base=0,
                                                        filter_size=1,
                                                        gaussian_sigma=None,
                                                        clip_sigma=(4, 4),
                                                        hysteresis_sigma=(1, 3),
                                                        fill_volume=216)

    nucleus_segment = mdata.nucleus_segment_get_or_create(nucleus_detect,
                                                          maxima_method='region_max',
                                                          maxima_footprint=7,
                                                          watershed_connectivity=5)

    cell_body_segment = mdata.cell_body_segment_get_or_create(nucleus_segment,
                                                              footprint=ndimage.generate_binary_structure(3, 1),
                                                              iterations=2)
    dfs_analysis = mdata.analyze_get_or_create(cell_body_segment)


@pytest.mark.db
@pytest.mark.skip
def test_e2e(mdata):
    prefixes = [
        '2020-02-18_23.07.42_20191104OFC5s1_DAPI_RFP',
        '2020-02-19_04.41.21_20191104OFC5s1',
    ]

    stitch_params = {'algorithm': 'single_fov', 'fov': 5}
    register_params = {'round_base': 0, 'stain_base': 'DAPI', 'upsample_factor': 1, 'depth_xy': 512}
    nucleus_detect_params = {
        'round_base': 0,
        'stain_base': 'DAPI',
        'filter_size': 1,
        'gaussian_sigma': None,
        'clip_sigma': (4, 4),
        'hysteresis_sigma': (1, 3),
        'fill_volume': 6 * 6 * 6,
        'depth_xy': 0,  # TODO: Change to 20
    }
    nucleus_segment_params = {
        'maxima_method': 'local_max',  # TODO: Change to 'region_max'
        'maxima_footprint': 4,
        'watershed_connectivity': 4
    }
    cell_body_segment_params = {
        'footprint': np.ones((1, 2, 2), dtype=np.bool),
        'iterations': 2,
    }
    analyze_params = {}

    acq = mdata.acquisition_create('20191104OFC5s1', '/media/ssd/data/raw/20191104OFC5s1')
    for rnd, prefix in enumerate(prefixes):
        mdata.acquisition_round_add_prefix(acq, rnd, prefix)

    stitch = mdata.stitch_get_or_create(acq, **stitch_params)
    for acq_rnd in acq.rounds:
        stitch_round = mdata.stitch_round_get_or_create(stitch, acq_rnd.rnd)
        #task = thick_pipeline.stitch_round_run(stitch_round, overwrite=True)
        #dask.compute(task)

    register = mdata.register_get_or_create(stitch, **register_params)
    nucleus_detect = mdata.nucleus_detect_get_or_create(register, **nucleus_detect_params)
    nucleus_segment = mdata.nucleus_segment_get_or_create(nucleus_detect, **nucleus_segment_params)
    cell_body_segment = mdata.cell_body_segment_get_or_create(nucleus_segment, **cell_body_segment_params)
    analyze = mdata.analyze_get_or_create(cell_body_segment, **analyze_params)

    _, tasks = thick_pipeline.process_stitch_to_analyze(analyze)
    #dask.compute(tasks)
