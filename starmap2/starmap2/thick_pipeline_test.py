"""Tests for thick_pipeline_test.py"""
import json
import os

import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
from scipy import ndimage
from sqlalchemy_utils import create_database, database_exists, drop_database
from trackpy import artificial
import xarray as xr

from starmap_db import thick_db
from starmap_db import thick_models
from starmap2 import storage
from starmap2 import thick_pipeline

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
    return thick_pipeline.ThickPipeline(db_engine)


@pytest.mark.db
def test_register_to_analyze(pline, tmp_path, monkeypatch):
    acq_name = 'test_register_to_analyze'
    acq_path = f'{tmp_path}/raw/{acq_name}'
    os.makedirs(acq_path)
    monkeypatch.setenv('STARMAP_PROCESSED_DATA_PATH', f'{tmp_path}/processed/')
    monkeypatch.setenv('STARMAP_VIZ_DATA_PATH', f'{tmp_path}/viz/')

    schema = {
        'rounds': [{
            'kind': 'stain',
            'channels': [{
                'encoding': 'DAPI'
            }, {
                'encoding': 'RFP'
            }]
        }, {
            'kind': 'sequential',
            'channels': [{
                'encoding': 'DAPI'
            }, {
                'encoding': 'Synpr'
            }],
        }]
    }

    acq_key = pline.api.acquisition.create(acq_name, acq_path, schema)
    pline.api.acquisition.round_prefix_add(acq_key, 0, 'round_0')
    pline.api.acquisition.round_prefix_add(acq_key, 1, 'round_1')

    pline.api.stitch_params.create('adjacent', algorithm='adjacent')
    stitch_key = pline.api.stitch.create(acq_key, 'adjacent')

    stitch_round_key_0 = pline.api.stitch.round_create(stitch_key, 0)
    stitch_round_key_1 = pline.api.stitch.round_create(stitch_key, 1)

    stitch_round_0 = pline.api.stitch_round.get(stitch_round_key_0)
    stitch_round_1 = pline.api.stitch_round.get(stitch_round_key_1)

    data_stitch = create_dataset()
    tasks = [
        storage.write_array(data_stitch[0], stitch_round_0.path),
        storage.write_array(data_stitch[1], stitch_round_1.path)
    ]
    dask.compute(tasks)

    pline.api.register_params.create('r0-DAPI-up1', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=4)
    pline.api.nucleus_detect_params.create('detect_baseline',
                                           round_base=0,
                                           stain_base='DAPI',
                                           filter_size=1,
                                           gaussian_sigma=None,
                                           clip_sigma=(4, 4),
                                           hysteresis_sigma=(1, 3),
                                           fill_volume=8,
                                           depth=1)
    pline.api.nucleus_segment_params.create('nuc_seg_baseline',
                                            maxima_method='region_max',
                                            maxima_footprint=7,
                                            watershed_connectivity=5)
    pline.api.cell_body_segment_params.create('cb_seg_baseline',
                                              footprint=ndimage.generate_binary_structure(3, 1),
                                              iterations=2)
    pline.api.analyze_params.create('none')

    register_key = pline.api.register.create(stitch_key, 'r0-DAPI-up1')
    nucleus_detect_key = pline.api.nucleus_detect.create(register_key, 'detect_baseline')
    nucleus_segment_key = pline.api.nucleus_segment.create(nucleus_detect_key, 'nuc_seg_baseline')
    cell_body_segment_key = pline.api.cell_body_segment.create(nucleus_segment_key, 'cb_seg_baseline')
    analyze_key = pline.api.analyze.create(cell_body_segment_key, 'none')

    dfs, tasks = pline.register_to_analyze_process(analyze_key)
    dask.compute(tasks)

    dfs, = dask.compute(dfs)
    df_nucleus, df_cell_body, df_nucleus_loc, df_cell_body_loc = dfs

    viz_tasks = []

    register_viz_key = pline.register_viz.create(parent_key=register_key)
    viz_tasks.append(pline.register_viz_process(register_viz_key))

    nucleus_detect_viz_key = pline.nucleus_detect_viz.create(parent_key=register_key)
    viz_tasks.append(pline.nucleus_detect_viz_process(nucleus_detect_viz_key))

    nucleus_segment_viz_key = pline.nucleus_segment_viz.create(parent_key=register_key)
    viz_tasks.append(pline.nucleus_segment_viz_process(nucleus_segment_viz_key))

    cell_body_segment_viz_key = pline.cell_body_segment_viz.create(parent_key=register_key)
    viz_tasks.append(pline.cell_body_segment_viz_process(cell_body_segment_viz_key))

    dask.compute(viz_tasks)

    expected_df_nucleus = pd.DataFrame(
        {
            'sum': [334063.0, 1363129.0, 334063.0, 1363129.0],
            'round': [0, 0, 1, 1],
            'channel': [0, 1, 0, 1],
        },
        index=pd.Index([1, 1, 1, 1], name='label'))
    pd.testing.assert_frame_equal(df_nucleus, expected_df_nucleus)

    expected_df_cell_body = pd.DataFrame(
        {
            'sum': [0.0, 135204.0, 0.0, 135204.0],
            'round': [0, 0, 1, 1],
            'channel': [0, 1, 0, 1],
        },
        index=pd.Index([1, 1, 1, 1], name='label'))
    pd.testing.assert_frame_equal(df_cell_body, expected_df_cell_body)

    expected_nucleus_loc = pd.DataFrame(
        {
            'count': [1413],
            'sum': [1413.],
            'com_0': [25.],
            'com_1': [25.],
            'com_2': [25.]
        },
        index=pd.Index([1], name='label'))
    pd.testing.assert_frame_equal(df_nucleus_loc, expected_nucleus_loc)

    expected_cell_body_loc = pd.DataFrame({'count': [1200]}, index=pd.Index([1], name='label'))
    pd.testing.assert_frame_equal(df_cell_body_loc, expected_cell_body_loc)


def create_dataset():
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data01 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    data10 = artificial.draw_spots(shape, pos, size=3, bitdepth=12)
    data11 = artificial.draw_spots(shape, pos, size=5, bitdepth=12)

    def make_arr(d_list, rnd):
        data = da.from_array(np.stack(d_list))
        dims = ['channel', 'z', 'y', 'x']
        arr = xr.DataArray(data,
                           dims=dims,
                           coords={'encoding': ('channel', ['DAPI', 'other'])},
                           name='image',
                           attrs={'resolution': [1, 1, 1]})
        arr = arr.expand_dims({'round': [rnd]})
        return arr.stack(volume=('round', 'channel')).transpose('volume', ...)

    return make_arr([data00, data01], 0), make_arr([data10, data11], 1)
