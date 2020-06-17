"""Tests for pipeline_thin.py"""
import os
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from trackpy import artificial
import xarray as xr

from starmap2 import storage
from starmap2 import thin_models
from starmap2 import utils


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
            'kind': 'combinatorial',
            'channels': [{
                'encoding': 'A'
            }, {
                'encoding': 'G'
            }]
        }, {
            'kind': 'combinatorial',
            'channels': [{
                'encoding': 'A'
            }, {
                'encoding': 'G'
            }],
        }]
    }

    models.add_acquisition(acq_name, acq_path, schema)

    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent'))

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    models.Stitch.insert1(stitch)

    data_stitch = create_dataset()

    models.PreprocessParams.insert1(
        dict(psf='test_psf',
             tophat_selem=utils.ellipsoid(4, 4, 4),
             psf_depth_multiplier=1,
             deconv_iters=2,
             chunk_xy=25,
             preprocess_params_name='test_preprocess'))
    preprocess = dict(**stitch, preprocess_params_name='test_preprocess')
    models.Preprocess.insert1(preprocess)

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': prefixes[rnd]})

        stitch_round_key = {**stitch, 'stitch_round': rnd}
        models.StitchRound().make(stitch_round_key)
        models.StitchRoundViz().make(stitch_round_key)

        stitch_round = (models.StitchRound & stitch_round_key).fetch1()
        dask.compute(storage.write_array(data_stitch[rnd], stitch_round['stitch_round_path']))

        preprocess_rnd = {**preprocess, 'preprocess_round': rnd}
        models.PreprocessRound().make(preprocess_rnd)
        models.PreprocessRoundViz().make(preprocess_rnd)

    models.RegisterParams.insert1(dict(register_params_name='r0-c0-d4', round_base=0, channel_base=0, depth_xy=4))
    register = dict(**preprocess, register_params_name='test_register')
    models.Register().make(register)
    models.RegisterViz().make(register)

    models.NormalizeParams.insert1(dict(normalize_params_name='r0', normalize_channel=0))
    normalize = dict(**register, normalize_params_name='test_normalize')
    models.Normalize().make(normalize)

    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5', featurize_round_base=0, featurize_crop_shape=[1, 3, 3]))
    featurize = dict(**normalize, featurize_params_name='test_featurize')
    models.Featurize().make(featurize)


def create_dataset():
    shape = (50, 50, 50)
    pos = [(25, 25, 25)]

    data00 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)
    data01 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)

    data10 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)
    data11 = artificial.draw_spots(shape, pos, size=3, bitdepth=4)

    def make_arr(d_list, rnd):
        data = da.from_array(np.stack(d_list))
        dims = ['channel', 'z', 'y', 'x']
        arr = xr.DataArray(data,
                           dims=dims,
                           coords={'encoding': ('channel', ['A', 'G'])},
                           name='image',
                           attrs={'resolution': [1, 1, 1]})
        arr = arr.expand_dims({'round': [rnd]})
        return arr.stack(volume=('round', 'channel')).transpose('volume', ...)

    return make_arr([data00, data01], 0), make_arr([data10, data11], 1)
