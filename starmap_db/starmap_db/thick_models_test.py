import uuid

import pytest

from starmap_db import thick_models


@pytest.fixture(name='models')
def fixture_models():
    prefix = 'dev_' + uuid.uuid4().hex[:16]
    schema, models = thick_models.get_schema(prefix)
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

    thick_models.add_acquisition(models, 'test_acq', 'test_acq_path', schema)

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
        models.StitchRound.insert1(stitch_rnd)
        models.StitchRoundData().make(stitch_rnd)

    assert len(models.StitchRoundData()) == 2

    models.StitchViz.insert1(stitch)
    stitch_rounds = models.StitchRound() & stitch
    for rnd in stitch_rounds.fetch(as_dict=True):
        stitch_viz_rnd = {**stitch, 'stitch_viz_round': rnd['stitch_round']}
        models.StitchVizRound.insert1(stitch_viz_rnd)
        models.StitchVizRoundData().make(stitch_viz_rnd)

    models.RegisterParams.insert1(
        dict(register_params_name='test_reg', round_base=0, stain_base='DAPI', upsample_factor=1, depth_xy=512))
    register = {**stitch, 'register_params_name': 'test_reg'}
    models.Register.insert1(register)

    models.NucleusDetectParams.insert1(
        dict(nucleus_detect_params_name='test_nuc_det',
             round_base=0,
             stain_base='DAPI',
             filter_size=1,
             gaussian_sigma=None,
             clip_sigma=(4, 4),
             hysteresis_sigma=(1, 3),
             fill_volume=216,
             depth=10))
    nuc_det = {**register, 'nucleus_detect_params_name': 'test_nuc_det'}
    models.NucleusDetect.insert1(nuc_det)

    models.NucleusSegmentParams.insert1(
        dict(nucleus_segment_params_name='test_nuc_seg',
             maxima_method='region_max',
             maxima_footprint=7,
             watershed_metric='distance',
             watershed_connectivity=5))
    nuc_seg = {**nuc_det, 'nucleus_segment_params_name': 'test_nuc_seg'}
    models.NucleusSegment.insert1(nuc_seg)

    models.CellBodySegmentParams.insert1(
        dict(cell_body_segment_params_name='test_cb_seg', footprint=[[[0, 0, 0], [0, 0, 0], [0, 0, 0]]], iterations=2))
    cb_seg = {**nuc_seg, 'cell_body_segment_params_name': 'test_cb_seg'}
    models.CellBodySegment.insert1(cb_seg)

    models.AnalyzeParams.insert1(dict(analyze_params_name='test_ana'))
    ana = {**cb_seg, 'analyze_params_name': 'test_ana'}
    models.Analyze.insert1(ana)
