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
    schema, models = thin_models.get_schema_and_models_from_args(prefix, f'{tmp_path}/processed/')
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
    psf_path = str(tmp_path / 'test_psf')

    # Insert acquisition into database.
    models.AcquisitionDoneFile.insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition.populate()

    # Set parameters for each pipeline stage
    models.StitchParams.insert1(dict(stitch_params_name='adjacent', algorithm='adjacent', chunks=CHUNKS))
    models.PreprocessParams.insert1(
        dict(deconv_psf_dirname=psf_path,
             deconv_depth_psf_multiplier=2,
             deconv_iters=20,
             tophat_selem=(3, 5, 5),
             filter_sigma=(1, 1, 1),
             preprocess_params_name='test_psf'))
    models.NormalizeParams.insert1(dict(normalize_params_name='r0', normalize_channel_base=0))
    models.RegisterParams.insert1(
        dict(register_params_name='r0-c0-d4',
             register_round_base=0,
             register_channel_base=0,
             register_depth=(0, 10, 10),
             register_upsample_factor=1))
    models.FeaturizeParams.insert1(
        dict(featurize_params_name='r0-3/5/5',
             featurize_round_base=0,
             featurize_depth=(0, 10, 10),
             featurize_minmass=100,
             featurize_diameter=(3, 5, 5),
             featurize_separation=(3, 5, 5),
             featurize_crop=[1, 3, 3]))

    # Insert a set of desired processing parameters for this acquisition.
    params = {
        'stitch_params_name': 'adjacent',
        'preprocess_params_name': 'test_psf',
        'normalize_params_name': 'r0',
        'register_params_name': 'r0-c0-d4',
        'featurize_params_name': 'r0-3/5/5',
    }
    models.Params.insert1(params)
    models.Processing.insert1({**params, 'acquisition_name': acq_name})

    # Create the fake data
    data_stitch = create_dataset()
    data_psf = create_psf()

    # Write fake psf to disk.
    dask.compute(storage.write_array(data_psf, psf_path))

    # Populate the expected per-round processings.
    models.Stitch.populate()
    models.Preprocess.populate()
    models.Normalize.populate()

    stitch = dict(acquisition_name=acq_name, stitch_params_name='adjacent')
    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        # Acquisition round inserted.
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': str(prefixes[rnd])})

        # Stitch is fake data from above.
        stitch_path = str(tmp_path / 'stitch' / str(rnd))
        stitch_round_key = {**stitch, 'acquisition_round': rnd, 'stitch_round_path': stitch_path}
        models.StitchRound().insert1(stitch_round_key, allow_direct_insert=True)
        dask.compute(storage.write_array(data_stitch[rnd], stitch_path))

        # Run the per-round preprocessing and normalization.
        models.PreprocessRound.populate()
        models.NormalizeRound.populate()

    # Run the full dataset registration and featurization.
    models.Register.populate()
    models.Featurize.populate()

    reg_path = (models.Register & params).fetch1('register_path')
    reg_arr = storage.read_array(reg_path)
    assert reg_arr.shape == (2, 2, 50, 50, 50)

    featurize_path = (models.Featurize & params).fetch1('featurize_path')
    df_features = storage.read_df(featurize_path, 'features')
    df_features = dask.compute(df_features)[0]
    assert df_features.shape == (0, 13)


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
        result = arr.stack(volume=('round', 'channel')).transpose('volume', ...).astype(np.uint16)
        result.attrs['resolution'] = [1, 1, 1]
        result.attrs['processing'] = [{'origin': 'thin_models_test.create_dataset'}]
        return result

    rnd0 = make_arr([data00, data01], 0)
    rnd1 = make_arr([data10, data11], 1)
    return rnd0, rnd1


def create_psf():
    return xr.DataArray(np.zeros((2, 3, 3, 3), np.uint16), dims=['wavelength_nm', 'z', 'y', 'x'], name='psf')
