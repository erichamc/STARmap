import uuid

import pytest

from starmap2 import thick_models


@pytest.fixture(name='models')
def fixture_models():
    prefix = 'dev_' + uuid.uuid4().hex[:16]
    schema, models = thick_models.get_schema(prefix, '/proc_dir', '/viz_dir')
    yield models
    schema.drop(force=True)


def test_all(models):
    round_prefixes = ['prefix0', 'prefix1']
    schema = {
        'rounds': [{
            'kind': 'kind0',
            'channels': [{
                'wavelength_nm': 400,
                'encoding': 'DAPI'
            }]
        }, {
            'kind': 'kind1',
            'channels': [{
                'wavelength_nm': 400,
                'encoding': 'DAPI'
            }, {
                'wavelength_nm': 500,
                'encoding': 'NISSL'
            }]
        }]
    }

    models.add_acquisition('test_acq', 'test_acq_path', schema)

    assert len(models.Acquisition()) == 1
    assert len(models.Acquisition.AcquisitionRound()) == 2
    assert len(models.Acquisition.AcquisitionChannel()) == 3

    models.StitchParams.insert1(dict(stitch_params_name='test_adjacent', algorithm='adjacent'))

    stitch = dict(acquisition_name='test_acq', stitch_params_name='test_adjacent')
    models.Stitch.insert1(stitch)

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': 'test_acq'}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']

        prefix = round_prefixes[rnd]
        acq_rnd_prefix = {**acq_round, 'acquisition_round_prefix': prefix}
        models.AcquisitionRoundPrefix.insert1(acq_rnd_prefix)

        stitch_rnd = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_rnd)
        models.StitchRoundViz().make(stitch_rnd)

    assert len(models.StitchRound()) == 2

    models.RegisterParams.insert1(
        dict(register_params_name='test_reg', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=512))
    register = {**stitch, 'register_params_name': 'test_reg'}
    models.Register().make(register)
    models.RegisterViz().make(register)

    models.DetectVolumeParams.insert1(dict(detect_volume_params_name='test_dv', round_base=0, stain_base='DAPI'))
    detect_volume = {**register, 'detect_volume_params_name': 'test_dv'}
    models.DetectVolume().make(detect_volume)

    models.NucleusDetectParams.insert1(
        dict(nucleus_detect_params_name='test_nuc_det',
             filter_size=1,
             gaussian_sigma=None,
             clip_sigma=(4, 4),
             hysteresis_sigma=(1, 3),
             fill_volume=216,
             depth=10))
    nuc_det = {**detect_volume, 'nucleus_detect_params_name': 'test_nuc_det'}
    models.NucleusDetect().make(nuc_det)
    models.NucleusDetectViz().make(nuc_det)

    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='test_nuc_seg',
             nucleus_segment_algorithm='cellpose',
             model_type='cyto',
             depth=0,
             gpu=1,
             net_avg=0,
             tile=0,
             cellprob_threshold=0))
    nuc_seg = {**nuc_det, 'nucleus_segment_params_name': 'test_nuc_seg'}
    models.NucleusSegment().make(nuc_seg)
    models.NucleusSegmentViz().make(nuc_seg)

    models.CellBodySegmentParams.insert1(
        dict(cell_body_segment_params_name='test_cb_seg', footprint=[[[0, 0, 0], [0, 0, 0], [0, 0, 0]]], iterations=2))
    cb_seg = {**nuc_seg, 'cell_body_segment_params_name': 'test_cb_seg'}
    models.CellBodySegment().make(cb_seg)
    models.CellBodySegmentViz().make(cb_seg)

    assert len(models.CellBodySegmentViz()) == 1
    cb_seg_viz = models.CellBodySegmentViz.fetch1()
    assert cb_seg_viz['cell_body_segment_viz_path'].startswith('/viz_dir/dev_')

    models.AnalyzeParams.insert1(dict(analyze_params_name='test_ana'))
    ana = {**cb_seg, 'analyze_params_name': 'test_ana'}
    models.Analyze().make(ana)

    assert len(models.Analyze()) == 1
    analyze = models.Analyze.fetch1()
    assert analyze['analyze_path'].startswith('/proc_dir/dev_')
