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

from starmap import io
from starmap import storage

TESTDATA = pathlib.Path(__file__).parent / 'testdata'
TESTDATA_BIG = pathlib.Path(__file__).parent / 'testdata.big' / 'models_test'
CHUNKS = (128, 512, 512)


@pytest.fixture(name='models')
def fixture_models(tmp_path, monkeypatch):
    monkeypatch.setenv('STARMAP_PROCESSED_DATA_PATH', str(tmp_path / 'processed'))
    monkeypatch.setenv('STARMAP_VIZ_DATA_PATH', str(tmp_path / 'viz'))
    monkeypatch.setenv('STARMAP_DB_PREFIX', 'dev_test' + uuid.uuid4().hex[:16])
    from starmap import thin_models
    schema, models = thin_models.get_schema_and_models()
    yield models
    schema.drop(force=True)


@pytest.mark.db
def test_thin_pipeline_after_stitch(models, testqueue, tmp_path):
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
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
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
        'specification_params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'stitch_params_name': 'adjacent',
        'preprocess_params_name': 'test_psf',
        'normalize_params_name': 'r0',
        'register_params_name': 'r0-c0-d4',
        'featurize_params_name': 'r0-3/5/5',
    }
    models.Specification.insert1(params)
    models.Processing.insert1({'acquisition_name': acq_name, 'specification_params_name': 'test-params'})

    # Create the fake data
    data_stitch = create_dataset()
    data_psf = create_psf()

    # Write fake psf to disk.
    dask.compute(storage.write_array(data_psf, psf_path))

    # Populate the expected per-round processings.
    models.TiffStack().populate()
    models.Stitch.populate()
    models.Preprocess.populate()
    models.Normalize.populate()

    tiff_stack = dict(acquisition_name=acq_name, tiff_stack_params_name='no-correction')
    stitch = {**tiff_stack, 'stitch_params_name': 'adjacent'}

    acq_rounds = models.Acquisition.AcquisitionRound() & {'acquisition_name': acq_name}
    for acq_round in acq_rounds.fetch('KEY'):
        # Acquisition round inserted.
        rnd = acq_round['acquisition_round']
        models.AcquisitionRoundPrefix.insert1({**acq_round, 'acquisition_round_prefix': str(prefixes[rnd])})
        md_key = {**acq_round, 'acquisition_round_stitch_params': [], 'acquisition_round_metadata': 0}
        models.AcquisitionRoundMetadata.insert1(md_key, allow_direct_insert=True)

        tiff_stack_round_key = {**tiff_stack, 'acquisition_round': rnd, 'tiff_stack_round_path': 'NOT_SET'}
        models.TiffStackRound().insert1(tiff_stack_round_key, allow_direct_insert=True)

        # Stitch is fake data from above.
        stitch_path = str(tmp_path / 'stitch' / str(rnd))
        stitch_round_key = {
            **stitch, 'acquisition_round': rnd,
            'stitch_round_path': stitch_path,
            'stitch_round_solutions_path': ''
        }
        models.StitchRound().insert1(stitch_round_key, allow_direct_insert=True)
        dask.compute(storage.write_array(data_stitch[rnd], stitch_path))

    # Run the per-round preprocessing and normalization.
    models.StitchRoundViz.populate()
    testqueue.check_and_purge(2)
    with dask.config.set(scheduler='synchronous'):
        # Need to run preprocessing in single thread to avoid GPU issues.
        models.PreprocessRound.populate()
    testqueue.check_and_purge(2)
    models.NormalizeRound.populate()
    testqueue.check_and_purge(2)

    # Run the full dataset registration and featurization.
    models.Register.populate()
    testqueue.check_and_purge(2)
    models.Featurize.populate()

    reg_path, reg_viz_path = (models.Register & params).fetch1('register_path', 'register_viz_path')
    reg_arr = storage.read_array(reg_path)
    assert reg_arr.shape == (2, 2, 50, 50, 50)
    reg_viz_arr = storage.read_cloudvolume(reg_viz_path, rnd=0)
    assert reg_viz_arr.shape == (50, 50, 50, 2)  # pylint: disable=no-member
    shifts_path = (models.Register & params).fetch1('register_shifts_path')
    shifts_arr = storage.read_array(shifts_path)
    assert shifts_arr.shape == (2, 2, 1, 1, 1, 3, 5)

    featurize_path = (models.Featurize & params).fetch1('featurize_path')
    df_features = storage.read_df(featurize_path)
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
        data = da.from_array(np.stack(d_list)).astype(np.uint16)
        dims = ['channel', 'z', 'y', 'x']
        processing = [{'unittest': 'thick_models_test'}]
        arr = xr.DataArray(data,
                           dims=dims,
                           coords={'encoding': ('channel', ['A', 'G'])},
                           name='image',
                           attrs={
                               'resolution': [1, 1, 1],
                               'processing': processing
                           })
        arr = arr.expand_dims({'round': [rnd]})
        arr.attrs['resolution'] = [1, 1, 1]
        arr.attrs['processing'] = [{'origin': 'thin_models_test.create_dataset'}]
        return arr

    rnd0 = make_arr([data00, data01], 0)
    rnd1 = make_arr([data10, data11], 1)
    return rnd0, rnd1


def create_psf():
    psf = np.zeros((2, 3, 3, 3), np.uint16)
    psf[:, 1, 1, 1] = 1
    return xr.DataArray(psf, dims=['channel', 'z', 'y', 'x'], name='psf')


@pytest.mark.db
@pytest.mark.bigdata
@pytest.mark.slow
def test_thin_pipeline_stitch(models, testqueue, tmp_path):

    psf_path = str(tmp_path / 'test_psf')

    # Insert a set of desired processing parameters
    models.TiffStackParams().insert1(dict(tiff_stack_params_name='no-correction'))
    models.StitchParams().insert1(
        dict(stitch_params_name='tstitch', algorithm='terastitch', stitch_channel=0, chunks=CHUNKS, use_gpu=True))
    models.PreprocessParams.insert1(
        dict(deconv_psf_dirname=psf_path,
             deconv_depth_psf_multiplier=2,
             deconv_iters=20,
             tophat_selem=(3, 5, 5),
             filter_sigma=(1, 1, 1),
             preprocess_params_name='test-psf'))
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

    params = {
        'specification_params_name': 'test-params',
        'tiff_stack_params_name': 'no-correction',
        'stitch_params_name': 'tstitch',
    }
    models.Specification.insert1(params)

    # Insert the acquisition done file.
    acq_name = 'testacq'
    prefix = 'testacq_round0_2020-02-03_14.16.23'
    done_file = TESTDATA_BIG / acq_name / (prefix + '.done')

    models.AcquisitionDoneFile().insert1(dict(acquisition_name=acq_name, acquisition_done_file=str(done_file)))
    models.Acquisition().populate()
    models.AcquisitionRoundPrefix().insert1(
        dict(acquisition_name=acq_name, acquisition_round=0, acquisition_round_prefix=prefix))
    models.AcquisitionRoundMetadata.populate()

    # Indicate that the acquisition should be processed with the parameters above.
    models.Processing.insert1({'acquisition_name': acq_name, 'specification_params_name': 'test-params'})

    models.TiffStack().populate()
    models.TiffStackRound().populate()

    models.Stitch().populate()
    models.StitchRound().populate()

    stitch_solutions_path = (models.StitchRound & params).fetch1('stitch_round_solutions_path')
    xml_files = io.listdir(stitch_solutions_path)
    expected_xml_files = {
        'CH_0_displproj.xml', 'CH_0_import.xml', 'CH_0_placetiles.xml', 'CH_0_displthres.xml', 'CH_0_displcompute.xml',
        'CH_0.xml', 'CH_1.xml', 'CH_1_import.xml', 'xml_import.xml'
    }
    assert set(xml_files) == expected_xml_files

    stitch_path = (models.StitchRound & params).fetch1('stitch_round_path')
    stitch_arr = storage.read_array(stitch_path)
    assert stitch_arr.shape == (1, 2, 55, 3973, 3964)

    models.StitchRoundViz().populate()
    testqueue.check_and_purge(2)
