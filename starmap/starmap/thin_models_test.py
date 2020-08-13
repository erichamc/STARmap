"""Tests for pipeline_thin.py"""
import pathlib
import shutil
import uuid

import dask
import dask.array as da
import numpy as np
import pytest
from trackpy import artificial
import xarray as xr

from starmap import storage
from starmap import thin_models

TESTDATA = pathlib.Path(__file__).parent / 'testdata'
CHUNKS = (128, 512, 512)


@pytest.fixture(name='models')
def fixture_models(tmp_path):
    prefix = 'dev_thin_' + uuid.uuid4().hex[:16]
    schema, models = thin_models.get_schema(prefix, f'{tmp_path}/processed/')
    yield models
    schema.drop(force=True)


@pytest.mark.db
def test_thin_pipeline(models, tmp_path):
    acq_name = 'thinpline'
    acq_path = tmp_path / 'raw' / acq_name
    acq_path.mkdir(parents=True)

    json_file = TESTDATA / 'thinpline_test_config.json'
    shutil.copy(json_file, acq_path)
    done_file = (acq_path / 'thinpline_test.done')

    prefixes = [acq_path / 'round_0', acq_path / 'round_1']

    models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition.populate()

    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent', chunks=CHUNKS))

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    models.Stitch.populate(stitch)

    data_stitch = create_dataset()

    models.PreprocessParams.insert1(
        dict(deconv_psf_dirname='test_psf',
             deconv_chunk=(-1, 200, 200),
             deconv_depth_psf_multiplier=2,
             deconv_iters=20,
             tophat_selem=None,
             filter_sigma=None,
             preprocess_params_name='test_psf'))
    preprocess = dict(**stitch, preprocess_params_name='test_psf')
    models.Preprocess.populate()

    models.NormalizeParams.insert1(dict(normalize_params_name='r0', normalize_channel_base=0))
    normalize = dict(**preprocess, normalize_params_name='r0')
    models.Normalize().populate()

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': str(prefixes[rnd])})

        stitch_path = str(tmp_path / 'stitch' / str(rnd))
        stitch_round_key = {**stitch, 'acquisition_round': rnd, 'stitch_round_path': stitch_path}
        models.StitchRound().insert1(stitch_round_key, allow_direct_insert=True)

        dask.compute(storage.write_array(data_stitch[rnd], stitch_path))

        preprocess_rnd = {
            **preprocess, 'acquisition_round': rnd,
            'preprocess_round_path': '/tmp',
            'preprocess_round_viz_path': '/tmp'
        }
        models.PreprocessRound().insert1(preprocess_rnd, allow_direct_insert=True)

        normalize_rnd = {
            **normalize, 'acquisition_round': rnd,
            'normalize_round_path': '/tmp',
            'normalize_round_viz_path': '/tmp'
        }
        models.NormalizeRound().insert1(normalize_rnd, allow_direct_insert=True)

    models.RegisterParams.insert1(
        dict(register_params_name='r0-c0-d4',
             register_round_base=0,
             register_channel_base=0,
             register_depth=(0, 200, 200),
             register_upsample_factor=1))
    register = dict(**normalize, register_params_name='r0-c0-d4', register_path='/tmp', register_viz_path='/tmp')
    models.Register().insert1(register, allow_direct_insert=True)

    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5',
             featurize_round_base=0,
             featurize_depth=(0, 10, 10),
             featurize_minmass=100,
             featurize_diameter=(3, 5, 5),
             featurize_separation=(3, 5, 5),
             featurize_crop=[1, 3, 3]))
    featurize = dict(**normalize,
                     register_params_name='r0-c0-d4',
                     featurize_params_name='r0-3/5/5',
                     featurize_path='/tmp')
    models.Featurize().insert1(featurize, allow_direct_insert=True)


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
