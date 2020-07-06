"""Tests for thick_pipeline_test.py"""
import os
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from scipy import ndimage
from trackpy import artificial
import xarray as xr

from starmap import pipeline_utils
from starmap import storage
from starmap import thick_models
from starmap import thick_pipeline


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = 'dev_thick_' + uuid.uuid4().hex[:16]
    schema, models = thick_models.get_schema(prefix, f'{tmp_path}/processed/')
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

    pipeline_utils.add_acquisition(models, acq_name, acq_path, schema)

    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent'))

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    models.Stitch.populate(stitch)

    data_stitch = create_dataset()

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefixes[rnd]})

        stitch_round_key = {**stitch, 'acquisition_round': rnd}
        models.StitchRound().populate(stitch_round_key)

        stitch_round = (models.StitchRound & stitch_round_key).fetch1()
        dask.compute(storage.write_array(data_stitch[rnd], stitch_round['stitch_round_path']))

    models.RegisterParams.insert1(
        dict(register_params_name='r0-DAPI-up1-d4', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=4))
    register = {**stitch, 'register_params_name': 'r0-DAPI-up1-d4'}

    models.DetectVolumeParams.insert1(dict(detect_volume_params_name='r0-DAPI', round_base=0, stain_base='DAPI'))
    detect_volume = {**register, 'detect_volume_params_name': 'r0-DAPI'}

    models.NucleusDetectParams.insert1(
        dict(nucleus_detect_params_name='baseline',
             filter_size=1,
             gaussian_sigma=None,
             clip_sigma=(4, 4),
             hysteresis_sigma=(1, 3),
             fill_volume=8,
             depth=1))
    nuc_det = {**detect_volume, 'nucleus_detect_params_name': 'baseline'}

    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='cellpose',
             nucleus_segment_algorithm='cellpose',
             model_type='cyto',
             depth=0,
             gpu=1,
             net_avg=0,
             tile=0,
             model_dir='/tmp',
             cellprob_threshold=0))
    nuc_seg = {**nuc_det, 'nucleus_segment_params_name': 'cellpose'}

    models.CellBodySegmentParams.insert1(
        dict(cell_body_segment_params_name='baseline', footprint=ndimage.generate_binary_structure(3, 1), iterations=2))
    cb_seg = {**nuc_seg, 'cell_body_segment_params_name': 'baseline'}

    models.AnalyzeParams.insert1(dict(analyze_params_name='none'))
    ana = {**cb_seg, 'analyze_params_name': 'none'}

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

    assert df_nucleus.shape == (28, 4)
    assert df_nucleus_loc.shape == (7, 5)
    assert df_cell_body.shape == (28, 4)
    assert df_cell_body_loc.shape == (7, 1)

    reg_path = (models.Register & register).fetch1('register_path')
    reg_arr = storage.read_array(reg_path)
    assert reg_arr.shape == (4, 50, 50, 50)

    # pylint: disable=no-member
    reg_viz_path = (models.Register & register).fetch1('register_viz_path')
    for rnd in [0, 1]:
        reg_viz_arr = storage.read_cloudvolume(reg_viz_path, rnd)
        assert reg_viz_arr.shape == (50, 50, 50, 2), 'round %d' % rnd

    det_vol_path, det_vol_viz_path = (models.DetectVolume & detect_volume).fetch1('detect_volume_path',
                                                                                  'detect_volume_viz_path')
    det_vol_arr = storage.read_array(det_vol_path)
    assert det_vol_arr.shape == (50, 50, 50)
    det_vol_viz_arr = storage.read_cloudvolume(det_vol_viz_path, rnd=0)
    assert det_vol_viz_arr.shape == (50, 50, 50, 1)

    nuc_det_path, nuc_det_viz_path = (models.NucleusDetect & nuc_det).fetch1('nucleus_detect_path',
                                                                             'nucleus_detect_viz_path')
    nuc_det_arr = storage.read_array(nuc_det_path)
    assert nuc_det_arr.shape == (50, 50, 50)
    nuc_det_viz_arr = storage.read_cloudvolume(nuc_det_viz_path, rnd=0)
    assert nuc_det_viz_arr.shape == (50, 50, 50, 1)

    nuc_seg_path, nuc_seg_viz_path = (models.NucleusSegment & nuc_seg).fetch1('nucleus_segment_path',
                                                                              'nucleus_segment_viz_path')
    nuc_seg_arr = storage.read_array(nuc_seg_path)
    assert nuc_seg_arr.shape == (50, 50, 50)
    nuc_seg_viz_arr = storage.read_cloudvolume(nuc_seg_viz_path, rnd=0)
    assert nuc_seg_viz_arr.shape == (50, 50, 50, 1)

    cb_seg_path, cb_seg_viz_path = (models.CellBodySegment & cb_seg).fetch1('cell_body_segment_path',
                                                                            'cell_body_segment_viz_path')
    cb_seg_arr = storage.read_array(cb_seg_path)
    assert cb_seg_arr.shape == (50, 50, 50)
    cb_seg_viz_arr = storage.read_cloudvolume(cb_seg_viz_path, rnd=0)
    assert cb_seg_viz_arr.shape == (50, 50, 50, 1)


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
