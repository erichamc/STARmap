"""Tests for thick_pipeline_test.py"""
import os
import uuid

import dask
import dask.array as da
import numpy as np
import pandas as pd
import pytest
from scipy import ndimage
from trackpy import artificial
import xarray as xr

from starmap2 import thick_models
from starmap2 import storage
from starmap2 import thick_pipeline


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = 'dev_thick_' + uuid.uuid4().hex[:16]
    schema, models = thick_models.get_schema(prefix, f'{tmp_path}/processed/', f'{tmp_path}/viz/')
    yield models
    schema.drop(force=True)


@pytest.mark.db
def test_register_to_analyze(models, tmp_path):
    acq_name = 'test_register_to_analyze'
    acq_path = f'{tmp_path}/raw/{acq_name}'
    os.makedirs(acq_path)

    prefixes = [f'{acq_path}/round_0', f'{acq_path}/round_1']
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

    models.add_acquisition(acq_name, acq_path, schema)

    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent'))

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    models.Stitch.insert1(stitch)

    data_stitch = create_dataset()

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefixes[rnd]})

        stitch_round_key = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_round_key)
        models.StitchRoundViz().make(stitch_round_key)

        stitch_round = (models.StitchRound & stitch_round_key).fetch1()
        dask.compute(storage.write_array(data_stitch[rnd], stitch_round['stitch_round_path']))

    models.RegisterParams.insert1(
        dict(register_params_name='r0-DAPI-up1-d4', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=4))
    register = {**stitch, 'register_params_name': 'r0-DAPI-up1-d4'}
    models.Register().make(register)
    models.RegisterViz().make(register)

    models.DetectVolumeParams.insert1(dict(detect_volume_params_name='r0-DAPI', round_base=0, stain_base='DAPI'))
    detect_volume = {**register, 'detect_volume_params_name': 'r0-DAPI'}
    models.DetectVolume().make(detect_volume)
    models.DetectVolumeViz().make(detect_volume)

    models.NucleusDetectParams.insert1(
        dict(nucleus_detect_params_name='baseline',
             filter_size=1,
             gaussian_sigma=None,
             clip_sigma=(4, 4),
             hysteresis_sigma=(1, 3),
             fill_volume=8,
             depth=1))
    nuc_det = {**detect_volume, 'nucleus_detect_params_name': 'baseline'}
    models.NucleusDetect().make(nuc_det)
    models.NucleusDetectViz().make(nuc_det)

    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='baseline',
             maxima_method='region_max',
             maxima_footprint=7,
             watershed_metric='distance',
             watershed_connectivity=5))
    nuc_seg = {**nuc_det, 'nucleus_segment_params_name': 'baseline'}
    models.NucleusSegment().make(nuc_seg)
    models.NucleusSegmentViz().make(nuc_seg)

    models.CellBodySegmentParams.insert1(
        dict(cell_body_segment_params_name='baseline', footprint=ndimage.generate_binary_structure(3, 1), iterations=2))
    cb_seg = {**nuc_seg, 'cell_body_segment_params_name': 'baseline'}
    models.CellBodySegment().make(cb_seg)
    models.CellBodySegmentViz().make(cb_seg)

    models.AnalyzeParams.insert1(dict(analyze_params_name='none'))
    ana = {**cb_seg, 'analyze_params_name': 'none'}
    models.Analyze().make(ana)

    pline = thick_pipeline.ThickPipeline(models)

    _, tasks = pline.process_register(register)
    dask.compute(tasks)

    _, tasks = pline.process_detect_volume(detect_volume)
    dask.compute(tasks)

    _, tasks = pline.process_nucleus_detect(nuc_det)
    dask.compute(tasks)

    _, tasks = pline.process_nucleus_segment(nuc_seg)
    dask.compute(tasks)

    _, tasks = pline.process_cell_body_segment(cb_seg)
    dask.compute(tasks)

    dfs, tasks = pline.process_analyze(ana)
    dfs, = dask.compute(dfs)

    df_nucleus, df_cell_body, df_nucleus_loc, df_cell_body_loc = dfs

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

    # Viz paths
    tasks = pline.process_register_viz(register)
    dask.compute(tasks)

    tasks = pline.process_detect_volume_viz(detect_volume)
    dask.compute(tasks)

    tasks = pline.process_nucleus_detect_viz(nuc_det)
    dask.compute(tasks)

    tasks = pline.process_nucleus_segment_viz(nuc_seg)
    dask.compute(tasks)

    tasks = pline.process_cell_body_segment_viz(cb_seg)
    dask.compute(tasks)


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
