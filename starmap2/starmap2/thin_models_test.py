import uuid

import pytest

from starmap2 import thin_models


@pytest.fixture(name='models')
def fixture_models():
    prefix = 'dev_' + uuid.uuid4().hex[:16]
    schema, models = thin_models.get_schema(prefix, '/proc_dir', '/viz_dir')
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

    models.PreprocessParams.insert1(
        dict(psf='test_psf',
             tophat_selem="",
             psf_depth_multiplier=2,
             deconv_iters=20,
             chunk_xy=200,
             preprocess_params_name='test_preprocess'))
    preprocess = dict(**stitch, preprocess_params_name='test_preprocess')
    models.Preprocess.insert1(preprocess)

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': 'test_acq'}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']

        prefix = round_prefixes[rnd]
        acq_rnd_prefix = {**acq_round, 'acquisition_round_prefix': prefix}
        models.AcquisitionRoundPrefix.insert1(acq_rnd_prefix)

        stitch_rnd = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_rnd)
        models.StitchRoundViz().make(stitch_rnd)

        preprocess_rnd = {**preprocess, 'preprocess_round': rnd}
        models.PreprocessRound().make(preprocess_rnd)
        models.PreprocessRoundViz().make(preprocess_rnd)

    models.RegisterParams.insert1(dict(register_params_name='test_register', round_base=0, channel_base=0,
                                       depth_xy=200))
    register = dict(**preprocess, register_params_name='test_register')
    models.Register().make(register)
    models.RegisterViz().make(register)

    models.NormalizeParams.insert1(dict(normalize_params_name='test_normalize', normalize_channel=2))
    normalize = dict(**register, normalize_params_name='test_normalize')
    models.Normalize().make(normalize)

    models.FeaturizeParams.insert1(
        dict(featurize_params_name='test_featurize', featurize_round_base=0, featurize_crop_shape=[0, 2]))
    featurize = dict(**normalize, featurize_params_name='test_featurize')
    models.Featurize().make(featurize)
