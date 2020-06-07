"""Tests for pipeline_thin.py"""
import os
import uuid

import pytest

from starmap_db import thin_models


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = 'dev_thin_' + uuid.uuid4().hex[:16]
    schema, models = thin_models.get_schema(prefix, f'{tmp_path}/processed/', f'{tmp_path}/viz/')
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

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefixes[rnd]})

        stitch_round_key = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_round_key)
        models.StitchRoundViz().make(stitch_round_key)

        #stitch_round = (models.StitchRound & stitch_round_key).fetch1()
        #dask.compute(storage.write_array(data_stitch[rnd], stitch_round['stitch_round_path']))

    # prefixes = [
    #     '2020-02-14_20.33.39_20200214ofcthinretro',
    #     '2020-02-15_03.09.43_20200214ofcthinretro',
    #     '2020-02-15_09.45.13_20200214ofcthinretro',
    #     '2020-02-15_16.20.45_20200214ofcthinretro',
    #     '2020-02-15_22.55.56_20200214ofcthinretro',
    #     '2020-02-16_05.31.15_20200214ofcthinretro',
    #     '2020-02-16_12.07.04_20200214ofcthinretro',
    #     '2020-02-16_19.01.42_20200214ofcthinretro',
    # ]

    # pline.stitch_params.create('fov_100', algorithm='single_fov', fov=100)
    # pline.preprocess_params.create('fiji', psf='fiji')
    # pline.register_params.create('baseline', round_base=0, channel_base=0, depth_xy=512)
    # pline.normalize_params.create('chn0', channel_base=0)
    # pline.featurize_params.create('rnd0_3-5-5', round_base=0, crop_shape=(3, 5, 5))

    # acq_key = pline.acquisition.create('20200214ofcthinretro',
    #                                    os.path.join(TESTDATA, 'pipeline_thin/raw/20200214ofcthinretro'))
    # for rnd, prefix in enumerate(prefixes):
    #     pline.acquisition.round_prefix_add(acq_key, rnd, prefix)

    # stitch_key = pline.stitch.create(acq_key, 'fov_100')
    # for rnd in range(len(prefixes)):
    #     unused_stitch_round_key = pline.stitch.round_create(stitch_key, rnd)

    # preprocess_key = pline.preprocess.create(stitch_key, 'fiji')
    # for rnd in range(len(prefixes)):
    #     pline.preprocess.round_create(preprocess_key, rnd)

    # register_key = pline.register.create(preprocess_key, 'baseline')
    # normalize_key = pline.normalize.create(register_key, 'chn0')
    # unused_featurize_key = pline.featurize.create(normalize_key, 'rnd0_3-5-5')
